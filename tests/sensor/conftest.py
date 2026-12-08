import json
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "sensor"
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
)


def cases() -> list[dict[str, Any]]:
    """Every capture with its expected result, written by tools/fixtures (Go)."""
    out = []
    for path in sorted(FIXTURES.glob("*.json")):
        case = json.loads(path.read_text(encoding="utf-8"))
        case["name"] = path.stem
        out.append(case)
    return out
