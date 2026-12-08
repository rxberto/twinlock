"""`twinlock simulate`: what breaks if the cryptography changes."""

import argparse
import json
import math
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from twinlock.adapters.report import safe

if TYPE_CHECKING:
    from twinlock.core.links import Links, Profile
    from twinlock.core.simulate import Change, Outcome, Verdict


def add_parser(commands: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    from twinlock.core.simulate import PRESETS

    p = commands.add_parser(
        "simulate",
        help="what breaks if you change the cryptography (modelled, with every input's origin)",
        description=(
            "Works out, for every link of the twin (or for one kind of link with --profile), "
            "how long a connection takes today and after the change, and whether it still "
            "works, gets slower or breaks. Every figure is modelled; every input says if it "
            "was measured, modelled or assumed. Edit the inputs with --links."
        ),
    )
    p.add_argument("--db", type=Path, default=Path("twin.db"), help="twin file (default twin.db)")
    p.add_argument("--aliases", type=Path, help="alias file: machines, networks, NAT")
    p.add_argument("--profile", help="simulate one kind of link instead of the twin (e.g. geo)")
    p.add_argument("--change", choices=sorted(PRESETS), default="hybrid",
                   help="what to change (default hybrid: X25519MLKEM768 only)")  # fmt: skip
    p.add_argument("--client-cert", action="store_true", help="clients also send a certificate")
    p.add_argument("--split-hellos-dropped", action="store_true",
                   help="something on the way drops ClientHellos of two packets")  # fmt: skip
    p.add_argument("--kind", help="with --profile: kind of machine (its timeout, e.g. atm)")
    p.add_argument("--links", type=Path, help="link profiles file (see examples/links.toml)")
    p.add_argument("--seed", type=int, default=0, help="seed of the random losses (default 0)")
    p.add_argument("--learned", action="store_true",
                   help="with --profile: also show the time corrected by the learned model "
                        "(docs/simulator/learning.md); verdicts still use the formula")  # fmt: skip
    p.add_argument("--json", action="store_true", help="print JSON")


def add_plan_parser(commands: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    p = commands.add_parser(
        "plan",
        help="what to change first and why: the migration in waves (no AI needed)",
        description=(
            "Splits the move to the hybrid post-quantum key exchange into waves: servers "
            "before their clients, links the simulator says would break fixed (and links it "
            "does not know checked) before their clients switch, the highest priority first, "
            "and at most --budget tasks per wave. The same twin always gives the same plan."
        ),
    )
    p.add_argument("--db", type=Path, default=Path("twin.db"), help="twin file (default twin.db)")
    p.add_argument("--aliases", type=Path, help="alias file: machines, networks, NAT")
    p.add_argument("--budget", type=int, default=10, help="tasks per wave (default 10)")
    p.add_argument("--links", type=Path, help="link profiles file (see examples/links.toml)")
    p.add_argument("--json", action="store_true", help="print JSON")


def run_plan(args: argparse.Namespace) -> int:
    from datetime import timedelta

    from twinlock.adapters.plan_report import build
    from twinlock.adapters.store.twin_db import Twin, TwinError
    from twinlock.core.links import LinksError
    from twinlock.core.plan import PlanError
    from twinlock.core.priority import parse_weights
    from twinlock.core.twin import AliasError
    from twinlock.twin_cli import _aliases

    try:
        if args.budget < 1:
            raise PlanError("--budget must be at least 1")
        if not args.db.exists():
            raise TwinError(f"{args.db} does not exist: build it with `twinlock twin import`")
        weights = parse_weights()
        with Twin(args.db, _aliases(args)) as twin:
            at = twin.latest()
            if at is None:
                print("The twin is empty.")
                return 0
            out = build(twin, at, timedelta(days=weights.forget_days), weights,
                        _links(args.links), args.budget)  # fmt: skip
    except (TwinError, AliasError, LinksError, PlanError) as err:
        print(f"twinlock: {err}", file=sys.stderr)
        return 2
    except OSError as err:
        print(f"twinlock: {err}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(out, indent=1))
        return 0
    waves = cast("list[dict[str, Any]]", out["waves"])
    print(f"Plan for the {out['change']}: {out['tasks']} tasks in {len(waves)} waves "
          f"of at most {args.budget} (assumed budget).")  # fmt: skip
    print("Servers first, then their clients; links that would break are fixed first.")
    for w in waves:
        print("")
        print(f"Wave {w['number']}")
        for t in w["tasks"]:
            print(f"  {t['action'].upper():<7} {safe(t['subject'])}  (priority {t['priority']:g})")
            print(f"          {safe(t['why'])}")
    return 0


def run(args: argparse.Namespace) -> int:
    from twinlock.adapters.store.twin_db import TwinError
    from twinlock.core.links import LinksError
    from twinlock.core.twin import AliasError

    try:
        return _run(args)
    except (TwinError, AliasError, LinksError) as err:
        print(f"twinlock: {err}", file=sys.stderr)
        return 2
    except OSError as err:
        print(f"twinlock: {err}", file=sys.stderr)
        return 1


def _links(path: Path | None) -> "Links":
    from twinlock.core.links import LinksError, default_links, parse_links

    if path is None:
        return default_links()
    try:
        return parse_links(path.read_text(encoding="utf-8"))
    except LinksError as err:
        raise LinksError(f"{path}: {err}") from err


def _learned(profile: "Profile", v: "Verdict") -> dict[str, Any] | None:
    from twinlock.adapters.learned_model import published

    model = published()
    if model is None or v.today is None or v.after is None:
        return None
    out: dict[str, Any] = {
        "validation_mean_error": model.validation_mean_error,
        "origin": "modelled",
        "source": "docs/simulator/learning.md (linear correction of the formula)",
    }
    for name, o in (("today_ms", v.today), ("after_ms", v.after)):
        if math.isinf(o.median_ms):
            return None
        factor = model.factor(profile, o.bytes_up, o.bytes_down)
        if factor is None:
            return None
        out[name] = round(o.median_ms * factor, 1)
    return out


def _shown(ms: float) -> str:
    return f"{ms / 1000:.2f} s" if ms >= 1000 else f"{ms:.0f} ms"


def _ms(o: "Outcome | None") -> str:
    if o is None or math.isinf(o.median_ms):
        return "-"
    return f"{o.median_ms / 1000:.2f} s" if o.median_ms >= 1000 else f"{o.median_ms:.0f} ms"


def _run(args: argparse.Namespace) -> int:
    from twinlock.core.simulate import CAUSES, PRESETS, Change, compare, describe

    links = _links(args.links)
    preset = PRESETS[args.change]
    change = Change(preset.kem, preset.signature, preset.chain, args.client_cert)
    title = describe(change, split_hello_dropped=args.split_hellos_dropped)
    if args.profile:
        profile = links.profiles.get(args.profile) or links.for_twin(args.profile)
        if profile is None:
            names = ", ".join(sorted(links.profiles))
            print(f"twinlock: no link profile {safe(args.profile)!r} ({names})", file=sys.stderr)
            return 2
        v = compare(links, profile, change, kind=args.kind,
                    split_hello_dropped=args.split_hellos_dropped, seed=args.seed)  # fmt: skip
        learned = _learned(profile, v) if args.learned else None
        if args.json:
            out = _verdict_json(v, profile.name, args.kind, title)
            if args.learned:
                out["learned"] = learned
            print(json.dumps(out, indent=1))
            return 0
        print(f"Change: {title}")
        print(f"Link: {profile.name} ({profile.description})")
        for name, value in v.detail.items():
            source = f": {value.source}" if value.source else ""
            print(f"  {name} = {value.value:g} ({value.origin}{safe(source)})")
        print(f"Today: {_ms(v.today)}   After: {_ms(v.after)}   (modelled)")
        if args.learned:
            if learned is None:
                print("Learned correction: none for this link (outside the links it learned "
                      "from, or no model published)")  # fmt: skip
            else:
                print(f"Learned correction: today {_shown(learned['today_ms'])}, after "
                      f"{_shown(learned['after_ms'])} (modelled; mean error on unseen links "
                      f"{learned['validation_mean_error']:.1%}; "
                      "the verdict uses the formula)")  # fmt: skip
        print(f"Result: {v.result.upper()}: {CAUSES.get(v.cause, v.cause)}")
        return 0
    return _twin(args, links, change, title)


def _twin(args: argparse.Namespace, links: "Links", change: "Change", title: str) -> int:
    from datetime import timedelta

    from twinlock.adapters.store.twin_db import Twin, TwinError
    from twinlock.core.priority import parse_weights
    from twinlock.core.simulate import CAUSES, cases, what_if
    from twinlock.twin_cli import _aliases

    if not args.db.exists():
        raise TwinError(f"{args.db} does not exist: build it with `twinlock twin import`")
    forget = timedelta(days=parse_weights().forget_days)
    with Twin(args.db, _aliases(args)) as twin:
        at = twin.latest()
        if at is None:
            print("The twin is empty.")
            return 0
        snap = twin.snapshot(at, forget)
        kinds = twin.kinds()
    results = what_if(snap, kinds, links, change,
                      split_hello_dropped=args.split_hellos_dropped, seed=args.seed)  # fmt: skip
    found, _ = cases(results)
    counts = {"works": 0, "slower": 0, "breaks": 0, "unknown": 0}
    for r in results:
        counts[r.verdict.result] += 1
    if args.json:
        out = {
            "change": title,
            "counts": counts,
            "cases": [
                {
                    **_verdict_json(c.verdict, c.profile, c.kind, title),
                    "links": c.links,
                    "transport": c.transport,
                }
                for c in found
            ],
        }
        print(json.dumps(out, indent=1))
        return 0
    print(f"Change: {title}")
    print(
        f"{len(results)} links: {counts['works']} work, {counts['slower']} slower, "
        f"{counts['breaks']} break, {counts['unknown']} unknown"
    )
    print("Times are modelled (median to the first answer); inputs are listed with --profile.")
    print("")
    print(
        f"{'RESULT':<8} {'LINKS':>5}  {'LINK':<14} {'MACHINES':<10} {'TODAY':>8} {'AFTER':>8}  WHY"
    )
    for c in found:
        print(
            f"{c.verdict.result.upper():<8} {c.links:>5}  {c.profile:<14} "
            f"{safe(c.kind or '-'):<10} "
            f"{_ms(c.verdict.today):>8} {_ms(c.verdict.after):>8}  "
            f"{CAUSES.get(c.verdict.cause, c.verdict.cause)}"
        )
    return 0


def _verdict_json(v: "Verdict", profile: str, kind: str | None, title: str) -> dict[str, object]:
    return {
        "profile": profile,
        "kind": kind,
        "change": title,
        "result": v.result,
        "cause": v.cause,
        "today": v.today.as_dict() if v.today else None,
        "after": v.after.as_dict() if v.after else None,
        "inputs": {
            k: {"value": x.value, "origin": x.origin, "source": x.source}
            for k, x in v.detail.items()
        },
    }
