"""docs/security/twinlock.cbom.json: the cryptography Twinlock itself uses.

The file is checked two ways: it is valid CycloneDX 1.6, and it matches the
code. Every source file it names still uses a cryptographic library, and every
file that uses one is named, so a new use cannot slip in unlisted.
"""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CBOM = ROOT / "docs" / "security" / "twinlock.cbom.json"
USES = re.compile(
    r"^\s*(import (ssl|hashlib|secrets|hmac)\b|from (cryptography|hashlib|secrets|ssl)\b)", re.M
)


def listed() -> set[str]:
    bom = json.loads(CBOM.read_text(encoding="utf-8"))
    return {p["value"] for c in bom["components"] for p in c.get("properties", [])
            if p["name"] == "twinlock:source"}  # fmt: skip


def test_it_is_valid_cyclonedx_1_6() -> None:
    validation = pytest.importorskip("cyclonedx.validation.json")
    from cyclonedx.schema import SchemaVersion

    validator = validation.JsonStrictValidator(SchemaVersion.V1_6)
    assert validator.validate_str(CBOM.read_text(encoding="utf-8")) is None


def test_every_use_of_a_cryptographic_library_is_listed() -> None:
    using = {str(p.relative_to(ROOT)) for p in (ROOT / "src").rglob("*.py")
             if USES.search(p.read_text(encoding="utf-8"))}  # fmt: skip
    assert using - listed() == set(), "add these files to docs/security/twinlock.cbom.json"


def test_every_listed_file_still_uses_one() -> None:
    for name in listed():
        path = ROOT / name
        assert path.exists(), name
        assert USES.search(path.read_text(encoding="utf-8")), name
