"""`twinlock twin ...`: build the twin from sources and ask it questions."""

import argparse
import sys
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

from twinlock.adapters.report import safe

if TYPE_CHECKING:
    from twinlock.adapters.store.twin_db import Twin
    from twinlock.core.priority import Weights
    from twinlock.core.twin import Aliases

DEFAULT_DB = Path("twin.db")
DEFAULT_PORT = 8765


def add_parser(commands: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    twin = commands.add_parser(
        "twin",
        help="remember the network: what is there, who talks to whom, what changed",
        description=(
            "The twin is one SQLite file on your machine. Import captures and probe files "
            "into it, then ask what depends on a service, what changed between two dates "
            "and what to change first."
        ),
    )
    sub = twin.add_subparsers(dest="twin_command", metavar="COMMAND", required=True)

    def common(p: argparse.ArgumentParser, *, query: bool = True) -> None:
        p.add_argument("--db", type=Path, default=DEFAULT_DB, help="twin file (default twin.db)")
        p.add_argument("--aliases", type=Path, help="alias file: machines, networks, NAT")
        if query:
            p.add_argument("--weights", type=Path, help="weights file (see examples/weights.toml)")
            p.add_argument(
                "--at", type=_date, help="look at the twin as on this date (default: latest)"
            )

    p = sub.add_parser("import", help="add captures and probe files to the twin")
    p.add_argument("sources", type=Path, nargs="+", help="captures and probe .json files")
    common(p, query=False)
    p.add_argument("--at", type=_date, help="date of probe files that do not carry one")

    p = sub.add_parser("bench", help="build the example bank (about 200 machines, two months)")
    p.add_argument("--db", type=Path, default=Path("bank.db"), help="twin file (default bank.db)")

    p = sub.add_parser("show", help="what the twin holds")
    common(p)

    p = sub.add_parser("changes", help="what changed between two dates")
    common(p)
    p.add_argument("--from", dest="since", type=_date, required=True, help="first date")
    p.add_argument("--to", dest="until", type=_date, help="second date (default: latest)")

    p = sub.add_parser("depends", help="what depends on a service")
    p.add_argument("target", help="machine name, address, or NAME:PORT")
    common(p)

    p = sub.add_parser("priorities", help="what to change first, with the arithmetic")
    common(p)
    p.add_argument("--top", type=int, default=10, help="how many to show (default 10)")

    p = sub.add_parser("serve", help="local API for the interface (127.0.0.1 only)")
    common(p)
    p.add_argument("--port", type=int, default=DEFAULT_PORT, help="port on 127.0.0.1")


def add_ui_parser(commands: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    ui = commands.add_parser(
        "ui",
        help="open the twin in your browser (127.0.0.1 only)",
        description=(
            "Serves the interface and the twin's API on 127.0.0.1 and opens your browser. "
            "Nothing leaves this machine."
        ),
    )
    ui.add_argument("--db", type=Path, default=DEFAULT_DB, help="twin file (default twin.db)")
    ui.add_argument("--aliases", type=Path, help="alias file: machines, networks, NAT")
    ui.add_argument("--weights", type=Path, help="weights file (see examples/weights.toml)")
    ui.add_argument("--port", type=int, default=DEFAULT_PORT, help="port on 127.0.0.1")
    ui.add_argument("--no-browser", action="store_true", help="do not open the browser")
    ui.add_argument(
        "--chat",
        action="store_true",
        help="turn on the chat with Claude: pseudonymised questions and tool "
        "answers go to Anthropic's API with your credentials (off by default)",
    )
    ui.add_argument(
        "--chat-cap",
        type=float,
        default=0.50,
        help="most US dollars a chat conversation may spend (default 0.50)",
    )
    ui.add_argument("--chat-model", default="claude-opus-5-5",
                    help="model for the chat")  # fmt: skip


UI_STATIC = Path(__file__).parent / "ui"


def add_demo_parser(commands: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    demo = commands.add_parser(
        "demo",
        help="see Twinlock at work on an example bank, in your browser (nothing to set up)",
        description=(
            "Builds an invented bank of about 200 machines over two months in a temporary "
            "folder and opens it in the interface on 127.0.0.1. Nothing leaves this machine, "
            "and nothing is kept when you stop it (Ctrl-C)."
        ),
    )
    demo.add_argument("--port", type=int, default=DEFAULT_PORT, help="port on 127.0.0.1")
    demo.add_argument("--no-browser", action="store_true", help="do not open the browser")


def _demo(args: argparse.Namespace) -> int:
    import tempfile

    from twinlock import bench
    from twinlock.adapters import api
    from twinlock.adapters.store.twin_db import TwinError
    from twinlock.core.priority import parse_weights
    from twinlock.core.twin import parse_aliases

    if not (UI_STATIC / "index.html").exists():
        raise TwinError("the interface is not built in this copy of Twinlock: run `make web` first")
    with tempfile.TemporaryDirectory(prefix="twinlock-demo-") as folder:
        db = Path(folder) / "example-bank.db"
        _bench(db, hint=False)
        print("This is an invented example bank: no real network, no real names.")
        api.serve(db, parse_aliases(bench.ALIASES), parse_weights(None, "default weights"),
                  args.port, static=UI_STATIC, browser=not args.no_browser,
                  scanner=scan_to_json, chat=None)  # fmt: skip
    return 0


def _ui(args: argparse.Namespace) -> int:
    from twinlock.adapters.api import serve
    from twinlock.adapters.store.twin_db import TwinError
    from twinlock.core.priority import parse_weights

    if not (UI_STATIC / "index.html").exists():
        raise TwinError("the interface is not built in this copy of Twinlock: run `make web` first")
    weights = parse_weights(
        args.weights.read_text(encoding="utf-8") if args.weights else None,
        str(args.weights) if args.weights else "default weights",
    )
    chat = None
    if args.chat:
        from twinlock.adapters.api import ChatSettings
        from twinlock.adapters.chat import client

        if not 0 < args.chat_cap <= 100:
            raise TwinError("--chat-cap must be more than 0 and at most 100 dollars")
        chat = ChatSettings(client, args.chat_cap, args.chat_model)
    serve(args.db, _aliases(args), weights, args.port, static=UI_STATIC,
          browser=not args.no_browser, scanner=scan_to_json, chat=chat)  # fmt: skip
    return 0


def scan_to_json(path: Path) -> str:
    """What the interface shows for a dropped capture: the scan JSON (scan-v1)."""
    from twinlock.adapters.report import to_json
    from twinlock.scan import scan

    result = scan(path)
    result.capture = "dropped capture"
    return to_json(result)


def _date(text: str) -> datetime:
    """A day means its last moment; a full time is taken as given (UTC if not said)."""
    try:
        if len(text) == 10:
            day = datetime.fromisoformat(text).date()
            return datetime.combine(day, time.max, tzinfo=UTC)
        when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as err:
        raise argparse.ArgumentTypeError(f"not a date: {text!r} (use 2026-11-30)") from err
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def run(args: argparse.Namespace) -> int:
    from twinlock.adapters.api import APIMissingError
    from twinlock.adapters.store.twin_db import TwinError
    from twinlock.core.priority import WeightsError
    from twinlock.core.twin import AliasError
    from twinlock.sources import SourceError

    try:
        return _run(args)
    except (TwinError, AliasError, WeightsError, SourceError, APIMissingError) as err:
        print(f"twinlock: {err}", file=sys.stderr)
        return 2
    except OSError as err:
        print(f"twinlock: {err}", file=sys.stderr)
        return 1


def _aliases(args: argparse.Namespace) -> "Aliases":
    from twinlock.core.twin import AliasError, Aliases, parse_aliases

    path = getattr(args, "aliases", None)
    if path is None:
        return Aliases()
    try:
        return parse_aliases(path.read_text(encoding="utf-8"))
    except AliasError as err:
        raise AliasError(f"{path}: {err}") from err


def _run(args: argparse.Namespace) -> int:
    from twinlock.adapters.store.twin_db import Twin, TwinError
    from twinlock.core.priority import parse_weights

    if args.command == "ui":
        return _ui(args)
    if args.command == "demo":
        return _demo(args)
    command = args.twin_command
    if command == "bench":
        return _bench(args.db)
    if command == "import":
        from twinlock.sources import sightings

        aliases = _aliases(args)
        read = list(sightings(args.sources, args.at))  # every source is read before the twin opens
        with Twin(args.db, aliases) as twin:
            stats = twin.add(read)
        print(f"{stats.sightings} handshakes read, {stats.new} new.")
        for warning in stats.warnings:
            print(f"warning: {safe(warning)}")
        return 0
    if not args.db.exists():
        raise TwinError(f"{args.db} does not exist: build it with `twinlock twin import`")
    weights = parse_weights(
        args.weights.read_text(encoding="utf-8") if args.weights else None,
        str(args.weights) if args.weights else "default weights",
    )
    forget = timedelta(days=weights.forget_days)
    with Twin(args.db, _aliases(args)) as twin:
        at = args.at or twin.latest()
        if at is None:
            print("The twin is empty.")
            return 0
        if command == "show":
            print(_show(twin, at, forget, weights.source))
        elif command == "changes":
            print(_changes(twin, args.since, args.until or at, forget))
        elif command == "depends":
            return _depends(twin, args.target, at, forget)
        elif command == "priorities":
            print(_priorities(twin, at, forget, weights, args.top))
        elif command == "serve":
            from twinlock.adapters.api import serve

            serve(args.db, _aliases(args), weights, args.port)
    return 0


def _bench(db: Path, hint: bool = True) -> int:
    from twinlock import bench
    from twinlock.adapters.store.twin_db import Twin
    from twinlock.core.twin import parse_aliases

    with Twin(db, parse_aliases(bench.ALIASES)) as twin:
        for month in (1, 2):
            twin.add(bench.generate(month))
        counts = twin.counts()
    print(
        f"Example bank in {db}: {counts['machines']} machines, {counts['services']} services, "
        f"{counts['links']} links, two months (October and November 2026)."
    )
    if hint:
        print(f"Try: twinlock twin changes --db {db} --from 2026-10-31 --to 2026-11-30")
    return 0


def _when(at: datetime) -> str:
    return at.strftime("%Y-%m-%d %H:%M UTC")


def _show(twin: "Twin", at: datetime, forget: timedelta, weights_source: str) -> str:
    snap = twin.snapshot(at, forget)
    machines = twin.machines(at, forget)
    inactive = sum(1 for m in machines if not m.active and m.last_seen is not None)
    states: dict[str, int] = {}
    for view in snap.services.values():
        states[view.state] = states.get(view.state, 0) + 1
    lines = [
        f"Twin on {_when(at)}",
        f"Not seen for {forget.days} days: inactive (assumed: forget.after_days, {weights_source})",
        "",
        "Measured, from the sightings:",
        f"{len(snap.machines)} active machines, {inactive} inactive",
        f"{len(snap.services)} active services: {states.get('pq', 0)} post-quantum, "
        f"{states.get('classical', 0)} classical, {states.get('unknown', 0)} unknown",
        f"{len(snap.links)} active links",
        "",
    ]
    for view in sorted(snap.services.values(), key=lambda v: (v.state, v.name)):
        lines.append(f"{view.state.upper():<10}{safe(view.name)}")
    return "\n".join(lines)


def _changes(twin: "Twin", since: datetime, until: datetime, forget: timedelta) -> str:
    from twinlock.core.twin import differences

    changes = differences(twin.snapshot(since, forget), twin.snapshot(until, forget))
    head = f"From {_when(since)} to {_when(until)}: {len(changes)} changes"
    return "\n".join([head, "", *(safe(c.describe()) for c in changes)])


def _depends(twin: "Twin", target: str, at: datetime, forget: timedelta) -> int:
    services = twin.find(target)
    if not services:
        print(f"twinlock: no service matches {safe(target)!r}", file=sys.stderr)
        return 1
    for service in services:
        found = twin.dependents(service, at, forget)
        snap_name = f"{safe(target)} port {service[1]}/{service[2]} ({service[3].upper()})"
        print(f"{len(found)} machines depend on {snap_name} on {_when(at)}")
        for d in found:
            indent = "  " * d.depth
            print(f"{indent}{safe(d.machine)}  (uses {safe(d.via)})")
    return 0


def _priorities(twin: "Twin", at: datetime, forget: timedelta, weights: "Weights", top: int) -> str:
    from twinlock.core.priority import score

    scores = sorted(
        (score(f, weights) for f in twin.facts(at, forget)), key=lambda s: (-s.total, s.subject)
    )
    lines = [
        f"What to change first on {_when(at)}",
        "score = state x exposure x (years the data must stay secret + years the change takes)",
        f"Every weight is an assumption from {weights.source}; edit them with --weights.",
        "",
    ]
    for n, s in enumerate([s for s in scores if s.total > 0][:top], 1):
        lines.append(f"{n:>2}. {safe(s.subject)}: {s.total:g}")
        lines.append(f"    {safe(s.explain())}")
    return "\n".join(lines)
