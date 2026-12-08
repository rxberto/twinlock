"""Command line entry point: `twinlock`."""

import argparse
from collections.abc import Sequence

from twinlock import __version__

DESCRIPTION = (
    "Twinlock builds a digital twin of your network and tells you which connections "
    "will break when you switch to post-quantum cryptography."
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="twinlock",
        description=DESCRIPTION,
        epilog="Early development: only --version and --help work for now.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    parser.parse_args(argv)
    parser.print_help()
    return 0
