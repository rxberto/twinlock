"""The scenarios: captures made by tools/fixtures (Go) with what Twinlock must say.

Each capture has a JSON next to it with the expected verdicts and a one-line
description of the situation. Adding a scenario needs no new test code.
"""

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "scenarios" / "data"
EXAMPLES = ROOT / "examples"
FIELDS = (
    "client",
    "server",
    "port",
    "sni",
    "protocol",
    "version",
    "group",
    "group_code",
    "state",
    "reason",
    "resumed",
    "ech",
    "alert",
    "hello_size",
    "hello_packets",
    "hint",
)


def cases() -> list[dict[str, Any]]:
    """Every capture with its expected result, written by tools/fixtures (Go)."""
    out = []
    for path in sorted([*FIXTURES.glob("*.json"), *EXAMPLES.glob("*.json")]):
        case = json.loads(path.read_text(encoding="utf-8"))
        if case.get("kind") == "probe":
            continue  # examples/probe.json: a probe file, not a capture
        case["name"] = path.stem
        case["path"] = path.parent / case["capture"]
        out.append(case)
    return out
