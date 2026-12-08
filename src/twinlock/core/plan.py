"""A migration plan: what to change first and why, without any language model.

The change planned is the one every agency recommends first: the hybrid
post-quantum key exchange (X25519MLKEM768). The plan is a list of tasks in
waves. It is deterministic (the same twin gives the same plan) and every
task says why it is there and why it waits for others.

Tasks:
- server: turn the hybrid key exchange on in a service that refuses it, is
  too old for it (TLS 1.2 or older), or whose state is not known;
- client: turn it on in a machine that does not offer it to a service;
- fix: links the simulator says would break once both ends use it (a
  narrowband satellite, a small MTU...): fix them before their clients switch;
- check: links whose result the simulator does not know: look before
  switching their clients. When in doubt, nothing is called safe.

Dependencies (the reasons are in the task's `why`):
- a client waits for the servers it uses. A server that offers the hybrid
  key exchange breaks no client (clients that do not offer it go on with the
  classical one), so servers can go first; a client's change only has an
  effect once its server offers it.
- a client waits for the fix or check of its links; when the clients
  already offer the hybrid key exchange, the server is the end that
  switches last, so the server waits for that fix or check instead.

Waves: each wave takes, among the tasks whose dependencies are all in
earlier waves, the ones with the highest priority (the twin's priority
score, after Mosca), up to the budget: how many tasks a team can do in one
wave (assumed, set by the user).
"""

from dataclasses import dataclass

from twinlock.core.simulate import LinkVerdict
from twinlock.core.twin import Snapshot, service_id

ACTION_ORDER = {"server": 0, "check": 1, "fix": 2, "client": 3}
# Reasons for which the server side must change.
SERVER_SIDE = {"server", "old_protocol", "mixed", "failed", "partial"}
# Reasons for which the clients must change.
CLIENT_SIDE = {"client", "old_protocol"}


class PlanError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Task:
    id: str
    action: str  # server, client, fix, check
    subject: str  # who changes
    priority: float  # the highest priority score it serves (assumed weights)
    after: tuple[str, ...]  # tasks that must be done in an earlier wave
    why: str


@dataclass(frozen=True, slots=True)
class Wave:
    number: int
    tasks: tuple[Task, ...]


def tasks_from(
    snapshot: Snapshot, scores: dict[str, float], verdicts: list[LinkVerdict]
) -> list[Task]:
    """The tasks a twin needs; `verdicts` are the simulator's, for the hybrid key exchange."""
    server_tasks: dict[str, Task] = {}
    for key, view in sorted(snapshot.services.items()):
        if view.state == "pq":
            continue
        reasons = set(view.reasons)
        if view.state == "unknown" or not reasons or reasons & SERVER_SIDE:
            held = ", ".join(sorted(reasons & SERVER_SIDE)) or "state not known"
            tid = f"server:{service_id(key)}"
            server_tasks[tid] = Task(
                tid, "server", view.name, scores.get(view.name, 0.0), (),
                f"Turn on the hybrid key exchange (X25519MLKEM768) in {view.name} "
                f"({held}). It goes first: clients that do not offer it keep working.",
            )  # fmt: skip

    groups: dict[str, tuple[str, list[str], float]] = {}  # task id -> (result, clients, priority)
    group_of: dict[tuple[str, tuple[str, int, str, str]], str] = {}
    for v in verdicts:
        if v.verdict.result in {"breaks", "unknown"}:
            action = "fix" if v.verdict.result == "breaks" else "check"
            tid = f"{action}:{v.profile}|{v.client_kind or '-'}"
            result, clients, prio = groups.get(tid, (v.verdict.cause, [], 0.0))
            clients.append(v.client_key)
            groups[tid] = (result, clients, max(prio, scores.get(v.service, 0.0)))
            group_of[(v.client_key, v.service_key)] = tid

    # A link that breaks does so once both ends use the hybrid key exchange: the
    # fix goes before whichever end switches last.
    client_needs: dict[str, tuple[set[str], set[str], float]] = {}
    server_after: dict[str, set[str]] = {}
    for client, key in sorted(snapshot.links):
        served = snapshot.services.get(key)
        if served is None or served.state == "pq":
            continue
        view = served
        server_tid = f"server:{service_id(key)}"
        reasons = set(view.reasons)
        client_changes = bool(reasons & CLIENT_SIDE) or view.state == "unknown" or not reasons
        group = group_of.get((client, key))
        if not client_changes:
            if group and server_tid in server_tasks:
                server_after.setdefault(server_tid, set()).add(group)
            continue
        after, services, prio = client_needs.get(client, (set(), set(), 0.0))
        if server_tid in server_tasks:
            after.add(server_tid)
        if group:
            after.add(group)
        services.add(view.name)
        client_needs[client] = (after, services, max(prio, scores.get(view.name, 0.0)))
    for tid, groups_first in server_after.items():
        t = server_tasks[tid]
        server_tasks[tid] = Task(
            t.id, t.action, t.subject, t.priority, tuple(sorted(groups_first)),
            t.why.replace(
                "It goes first: clients that do not offer it keep working.",
                "Its clients already offer it, so it waits for the fix or check of their links.",
            ),
        )  # fmt: skip

    out = list(server_tasks.values())
    for tid, (cause, clients, prio) in sorted(groups.items()):
        action, group = tid.split(":", 1)
        profile, kind = group.split("|")
        who = f"{len(set(clients))} {'machines' if len(set(clients)) != 1 else 'machine'}"
        what = f"kind {kind}" if kind != "-" else "of no declared kind"
        if action == "fix":
            why = (
                f"The simulator says these links break with the hybrid key exchange "
                f"({cause}): {who} on {profile} links, {what}. Fix them (a remedy, a longer "
                "wait, a smaller handshake) before their clients switch."
            )
        else:
            why = (
                f"The simulator does not know what happens on these links ({cause}): "
                f"{who} on {profile} links, {what}. Check them before their clients switch."
            )
        out.append(Task(tid, action, f"{profile} links, {what}", prio, (), why))  # fmt: skip
    for client, (after, services, prio) in sorted(client_needs.items()):
        label = snapshot.machines.get(client, client)
        names = ", ".join(sorted(services)[:3]) + (" and more" if len(services) > 3 else "")
        waits = []
        if any(a.startswith("server:") for a in after):
            waits.append("the servers it uses")
        if any(a.startswith(("fix:", "check:")) for a in after):
            waits.append("the fix or check of its links")
        why = f"Turn on the hybrid key exchange in {label}, which uses {names}."
        if waits:
            why += f" It waits for {' and '.join(waits)}."
        out.append(Task(f"client:{client}", "client", label, prio, tuple(sorted(after)), why))
    return out


def schedule(tasks: list[Task], budget: int) -> list[Wave]:
    """Waves of at most `budget` tasks; a task only after everything it waits for."""
    if budget < 1:
        raise PlanError("budget must be at least one task per wave")
    by_id = {t.id: t for t in tasks}
    if len(by_id) != len(tasks):
        raise PlanError("two tasks have the same id")
    for t in tasks:
        missing = [a for a in t.after if a not in by_id]
        if missing:
            raise PlanError(f"{t.id} waits for an unknown task: {missing[0]}")
    done: set[str] = set()
    waves: list[Wave] = []
    left = sorted(tasks, key=lambda t: (-t.priority, ACTION_ORDER.get(t.action, 9), t.id))
    while left:
        ready = [t for t in left if all(a in done for a in t.after)]
        if not ready:
            raise PlanError(f"the tasks wait for each other in a cycle: {left[0].id}")
        chosen = ready[:budget]
        waves.append(Wave(len(waves) + 1, tuple(chosen)))
        done.update(t.id for t in chosen)
        chosen_ids = {t.id for t in chosen}
        left = [t for t in left if t.id not in chosen_ids]
    return waves
