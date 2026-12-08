"""Command line entry point: `twinlock`."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from twinlock import __version__

DESCRIPTION = (
    "Twinlock builds a digital twin of your network and tells you which connections "
    "will break when you switch to post-quantum cryptography."
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="twinlock",
        description=DESCRIPTION,
        epilog="Run `twinlock scan --help` for the options of a command.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")
    scan = commands.add_parser(
        "scan",
        help="read a capture and say which connections are post-quantum",
        description=(
            "Read a pcap or pcapng capture and report, for every TLS, SSH and QUIC "
            "connection, which key exchange was agreed. Nothing leaves your machine."
        ),
    )
    scan.add_argument("capture", type=Path, help="pcap or pcapng file")
    scan.add_argument("--json", action="store_true", help="print JSON instead of a table")
    probe = commands.add_parser(
        "probe",
        help="ask the servers you list which cryptography they accept",
        description=(
            "Connect to the hosts listed in a targets file and report, for each one, "
            "the TLS versions it accepts, whether it chooses a post-quantum key "
            "exchange, and its certificate chain. Only listed hosts are contacted, "
            "at most once per second each. Use it only on servers you own or have "
            "written permission to test."
        ),
    )
    probe.add_argument("--targets", type=Path, help="TOML file listing the hosts (required)")
    probe.add_argument("--only", metavar="HOST", help="probe only this host from the list")
    probe.add_argument(
        "--repeat",
        type=int,
        default=2,
        choices=range(1, 6),
        metavar="N",
        help="ask each server N times, for load balancers that answer differently (1-5)",
    )
    probe.add_argument(
        "--dry-run", action="store_true", help="show what would be contacted, send nothing"
    )
    probe.add_argument("--json", action="store_true", help="print JSON instead of a table")
    report = commands.add_parser(
        "report",
        help="write the inventory report (Spanish) from captures and probe files",
        description=(
            "Join captures and `twinlock probe --json` files into one inventory and write "
            "a report for people: a one-page summary and a card per service with the "
            "fields of the Spanish post-quantum roadmap. It certifies nothing."
        ),
    )
    report.add_argument("sources", type=Path, nargs="+", help="captures and probe .json files")
    report.add_argument("--lang", choices=["es"], default="es", help="language (es)")
    report.add_argument(
        "--format", choices=["html", "md"], help="html or md (default: from -o, else html)"
    )
    report.add_argument("-o", "--output", type=Path, help="file to write (default: print)")
    cbom = commands.add_parser(
        "cbom",
        help="export the inventory as a CycloneDX 1.6 CBOM",
        description=(
            "Join captures and probe files into one inventory and export it as a "
            "CycloneDX 1.6 cryptographic bill of materials (JSON)."
        ),
    )
    cbom.add_argument("sources", type=Path, nargs="+", help="captures and probe .json files")
    cbom.add_argument("-o", "--output", type=Path, help="file to write (default: print)")
    from twinlock import twin_cli

    twin_cli.add_parser(commands)
    twin_cli.add_ui_parser(commands)
    twin_cli.add_demo_parser(commands)
    from twinlock import simulate_cli

    simulate_cli.add_parser(commands)
    simulate_cli.add_plan_parser(commands)
    from twinlock import quantum_cli

    quantum_cli.add_parsers(commands)
    from twinlock import mcp_server

    mcp_server.add_parser(commands)
    from twinlock import chat_cli

    chat_cli.add_parser(commands)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "scan":
        return _scan(args.capture, as_json=args.json)
    if args.command == "probe":
        return _probe(args)
    if args.command in ("report", "cbom"):
        return _inventory(args)
    if args.command in ("twin", "ui", "demo"):
        from twinlock import twin_cli

        return twin_cli.run(args)
    if args.command == "simulate":
        from twinlock import simulate_cli

        return simulate_cli.run(args)
    if args.command == "ask":
        from twinlock import chat_cli

        return chat_cli.run(args)
    if args.command == "mcp":
        from twinlock import mcp_server

        return mcp_server.run(args)
    if args.command == "plan":
        from twinlock import simulate_cli

        return simulate_cli.run_plan(args)
    if args.command in ("satellite", "quantum"):
        from twinlock import quantum_cli

        return quantum_cli.run(args)
    parser.print_help()
    return 0


def _scan(path: Path, *, as_json: bool) -> int:
    from twinlock.adapters.capture.files import CaptureError
    from twinlock.adapters.report import table, to_json
    from twinlock.scan import scan

    try:
        result = scan(path)
    except (OSError, CaptureError) as err:
        print(f"twinlock: {err}", file=sys.stderr)
        return 1
    print(to_json(result) if as_json else table(result))
    return 0


NO_TARGETS = (
    "twinlock: no targets file. Twinlock only contacts hosts you list: write them in a "
    "TOML file (see examples/targets.toml) and pass --targets FILE."
)


def _probe(args: argparse.Namespace) -> int:
    from twinlock.adapters.probe.output import dry_run, table, to_json
    from twinlock.adapters.probe.run import plan, probe_all
    from twinlock.core.targets import TargetError, endpoints, parse_targets

    if args.targets is None:
        print(NO_TARGETS, file=sys.stderr)
        return 2
    try:
        targets = parse_targets(args.targets.read_text(encoding="utf-8"))
        chosen = endpoints(targets, only=args.only)
    except OSError as err:
        print(f"twinlock: cannot read the targets file: {err}", file=sys.stderr)
        return 2
    except (TargetError, UnicodeDecodeError) as err:
        print(f"twinlock: {args.targets}: {err}", file=sys.stderr)
        return 2
    if args.dry_run:
        print(dry_run(chosen, plan(args.repeat)))
        return 0
    results = probe_all(chosen, repeat=args.repeat)
    print(to_json(results) if args.json else table(results))
    return 0


def _inventory(args: argparse.Namespace) -> int:
    from twinlock.sources import SourceError, load

    try:
        inventory = load(args.sources)
    except SourceError as err:
        print(f"twinlock: {err}", file=sys.stderr)
        return 1
    if args.command == "cbom":
        from twinlock.adapters.cbom import to_json

        text = to_json(inventory)
    else:
        from twinlock.adapters.inventory_report import RENDERERS, build

        fmt = args.format or ("md" if args.output and args.output.suffix == ".md" else "html")
        text = RENDERERS[fmt](build(inventory))
    if args.output is None:
        print(text, end="")
        return 0
    try:
        _write_private(args.output, text)
    except OSError as err:
        print(f"twinlock: cannot write {args.output}: {err}", file=sys.stderr)
        return 1
    print(f"twinlock: wrote {args.output}", file=sys.stderr)
    return 0


def _write_private(path: Path, text: str) -> None:
    """Reports describe a network: a new file is readable by its owner only."""
    import os

    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
