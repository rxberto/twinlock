"""The migration plan: waves that respect every dependency, with reasons."""

import random
from datetime import UTC, datetime

import pytest

from twinlock.core import plan
from twinlock.core.simulate import LinkVerdict, Verdict
from twinlock.core.twin import ServiceView, Snapshot

NOW = datetime(2026, 12, 8, tzinfo=UTC)
STATES = ("pq", "classical", "unknown")
REASONS = ("ok", "server", "client", "old_protocol", "partial", "failed", "mixed")
RESULTS = ("works", "slower", "breaks", "unknown")


def random_network(rng: random.Random) -> tuple[Snapshot, dict[str, float], list[LinkVerdict]]:
    machines = {f"m{i}": f"machine-{i}" for i in range(rng.randint(1, 40))}
    keys = list(machines)
    services = {}
    for i in range(rng.randint(1, 30)):
        key = (rng.choice(keys), 400 + i, "tcp", "tls")
        state = rng.choice(STATES)
        reasons = () if state == "pq" else tuple(rng.sample(REASONS[1:], rng.randint(0, 2)))
        services[key] = ServiceView(machines[key[0]], key[0], key[1], "tcp", "tls", state,
                                    (), (), None, reasons)  # fmt: skip
    links = {(rng.choice(keys), rng.choice(list(services))) for _ in range(rng.randint(0, 80))}
    links = {(c, s) for c, s in links if c != s[0]}
    snap = Snapshot(NOW, machines, services, links)
    scores = {v.name: round(rng.uniform(0, 100), 1) for v in services.values()}
    verdicts = [
        LinkVerdict(machines[c], c, None, services[s].name, s, "internet",
                    Verdict(rng.choice(RESULTS), "timeout", None, None))
        for c, s in sorted(links)
    ]  # fmt: skip
    return snap, scores, verdicts


@pytest.mark.parametrize("seed", range(100))
def test_waves_respect_every_dependency_in_random_networks(seed: int) -> None:
    rng = random.Random(seed)  # noqa: S311 - reproducible test networks, not secrets
    snap, scores, verdicts = random_network(rng)
    tasks = plan.tasks_from(snap, scores, verdicts)
    budget = rng.randint(1, 12)
    waves = plan.schedule(tasks, budget)
    wave_of = {t.id: w.number for w in waves for t in w.tasks}
    assert sorted(wave_of) == sorted(t.id for t in tasks)  # each task exactly once
    assert sum(len(w.tasks) for w in waves) == len(tasks)
    for t in tasks:
        for before in t.after:
            assert wave_of[before] < wave_of[t.id], f"{t.id} before {before}"
    assert all(0 < len(w.tasks) <= budget for w in waves)
    assert [w.number for w in waves] == list(range(1, len(waves) + 1))
    # The same network always gives the same plan.
    assert plan.schedule(plan.tasks_from(snap, scores, verdicts), budget) == waves
    # Rules: every client change waits for the servers it uses, and for its links' fixes.
    for t in tasks:
        assert t.why
        if t.action == "client":
            for before in t.after:
                assert before.startswith(("server:", "fix:", "check:"))


def test_a_post_quantum_network_needs_no_plan() -> None:
    key = ("m1", 443, "tcp", "tls")
    snap = Snapshot(NOW, {"m1": "a", "m2": "b"},
                    {key: ServiceView("a", "m1", 443, "tcp", "tls", "pq", (), (), None, ())},
                    {("m2", key)})  # fmt: skip
    assert plan.tasks_from(snap, {}, []) == []
    assert plan.schedule([], 5) == []


def test_servers_come_before_clients_and_broken_links_are_fixed_first() -> None:
    web = ("srv", 443, "tcp", "tls")
    snap = Snapshot(
        NOW, {"srv": "web", "atm": "atm-1", "pc": "desk-1"},
        {web: ServiceView("web", "srv", 443, "tcp", "tls", "classical", (), (), None,
                          ("server", "client"))},
        {("atm", web), ("pc", web)},
    )  # fmt: skip
    verdicts = [
        LinkVerdict("atm-1", "atm", "atm", "web TLS 443/tcp", web, "iot_satellite",
                    Verdict("breaks", "timeout", None, None)),
        LinkVerdict("desk-1", "pc", None, "web TLS 443/tcp", web, "lan",
                    Verdict("works", "none", None, None)),
    ]  # fmt: skip
    tasks = {t.id: t for t in plan.tasks_from(snap, {"web TLS 443/tcp": 50}, verdicts)}
    assert set(tasks) == {"server:srv|443/tcp/tls", "client:atm", "client:pc",
                          "fix:iot_satellite|atm"}  # fmt: skip
    assert "fix:iot_satellite|atm" in tasks["client:atm"].after
    assert "server:srv|443/tcp/tls" in tasks["client:pc"].after
    waves = plan.schedule(list(tasks.values()), budget=10)
    assert [t.id for t in waves[0].tasks] == ["server:srv|443/tcp/tls", "fix:iot_satellite|atm"]
    assert "break with the hybrid" in tasks["fix:iot_satellite|atm"].why


def test_only_the_side_that_holds_it_back_changes() -> None:
    a, b = ("s1", 443, "tcp", "tls"), ("s2", 443, "tcp", "tls")
    snap = Snapshot(
        NOW, {"s1": "one", "s2": "two", "c": "client"},
        {a: ServiceView("one", "s1", 443, "tcp", "tls", "classical", (), (), None, ("client",)),
         b: ServiceView("two", "s2", 443, "tcp", "tls", "classical", (), (), None, ("server",))},
        {("c", a)},
    )  # fmt: skip
    ids = {t.id for t in plan.tasks_from(snap, {}, [])}
    assert ids == {"client:c", "server:s2|443/tcp/tls"}


def test_a_cycle_or_a_missing_task_is_refused() -> None:
    x = plan.Task("x", "server", "x", 1, ("y",), "because")
    y = plan.Task("y", "server", "y", 1, ("x",), "because")
    with pytest.raises(plan.PlanError, match="cycle"):
        plan.schedule([x, y], 3)
    with pytest.raises(plan.PlanError, match="unknown"):
        plan.schedule([plan.Task("z", "server", "z", 1, ("nope",), "b")], 3)
    with pytest.raises(plan.PlanError, match="budget"):
        plan.schedule([], 0)


def test_higher_priority_goes_first_within_what_is_ready() -> None:
    tasks = [plan.Task(f"t{i}", "server", f"s{i}", float(i), (), "b") for i in range(5)]
    waves = plan.schedule(tasks, budget=2)
    assert [[t.id for t in w.tasks] for w in waves] == [["t4", "t3"], ["t2", "t1"], ["t0"]]
