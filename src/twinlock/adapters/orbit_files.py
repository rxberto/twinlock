"""Orbital elements on disk: the ones Twinlock ships, or a file the user gives."""

import re
from importlib import resources
from pathlib import Path

from twinlock.core.orbits import OrbitsError, Stored, parse

MAX_BYTES = 2_000_000  # a large constellation is about 1 MB of element sets


def load(path: Path) -> Stored:
    if path.stat().st_size > MAX_BYTES:
        raise OrbitsError(f"{path.name}: larger than {MAX_BYTES:,} bytes")
    return parse(path.read_text(encoding="utf-8"), path.name)


def bundled(name: str) -> Stored:
    """A constellation stored with Twinlock, by name (such as orbcomm)."""
    if not re.fullmatch(r"[a-z0-9_-]{1,40}", name):
        raise OrbitsError(f"{name!r} is not a stored constellation")
    files = resources.files("twinlock.data") / "orbits" / f"{name}.tle"
    if not files.is_file():
        raise OrbitsError(f"no stored elements for {name!r}")
    return parse(files.read_text(encoding="utf-8"), f"{name}.tle")
