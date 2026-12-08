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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "scan":
        return _scan(args.capture, as_json=args.json)
    if args.command == "probe":
        return _probe(args)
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
