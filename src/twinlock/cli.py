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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "scan":
        return _scan(args.capture, as_json=args.json)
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
