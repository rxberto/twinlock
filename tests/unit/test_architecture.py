"""The layers stay apart: core decides, adapters talk to the outside world.

core may only import the standard library's plain data tools and core itself,
so a verdict can never depend on how bytes were read or where they go.
"""

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "twinlock"
CORE_MAY_IMPORT = {
    "__future__",
    "base64",  # key server answers: encoding, no input or output
    "collections",
    "dataclasses",
    "datetime",
    "enum",
    "hashlib",  # the simulator's seeded draws: pure arithmetic, no input or output
    "ipaddress",
    "math",
    "sgp4",  # orbit propagation: Vallado's reference SGP4, pure maths (MIT)
    "struct",
    "tomllib",
    "typing",
    "uuid",  # key IDs of the simulated key server
    "zoneinfo",  # local hours of a site: data, no input or output
    "twinlock.core",
}


def imports(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def test_core_reads_nothing_and_knows_no_adapter() -> None:
    for path in sorted((SRC / "core").glob("*.py")):
        for name in imports(path):
            allowed = any(name == ok or name.startswith(ok + ".") for ok in CORE_MAY_IMPORT)
            assert allowed, f"{path.name} imports {name}"


def test_adapters_do_not_import_the_pipeline_or_the_cli() -> None:
    for path in sorted((SRC / "adapters").rglob("*.py")):
        for name in imports(path):
            assert name not in {"twinlock.scan", "twinlock.cli"}, f"{path.name} imports {name}"
