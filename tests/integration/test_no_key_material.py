"""No file Twinlock writes contains key material or traffic content.

Every output (scan table and JSON, probe JSON, report in HTML and Markdown,
CBOM, and the twin file) is searched for every random-looking 16-byte slice of the capture it
came from (key shares, randoms, encrypted records), raw, as hex and as base64.
"""

import base64
import sqlite3
from pathlib import Path

import pytest
from support.probes import intranet_probe
from support.scenarios import EXAMPLES, cases
from support.secrets import leaks, opaque_runs

from twinlock.adapters import cbom
from twinlock.adapters.inventory_report import build, to_html, to_markdown
from twinlock.adapters.probe.output import from_json
from twinlock.adapters.probe.output import to_json as probe_json
from twinlock.adapters.report import table
from twinlock.adapters.report import to_json as scan_json
from twinlock.adapters.store.twin_db import Twin
from twinlock.core.inventory import Inventory
from twinlock.scan import scan
from twinlock.sources import sightings


def everything(capture: Path) -> dict[str, str]:
    result = scan(capture)
    probes = probe_json([intranet_probe()])
    inv = Inventory()
    inv.add_scan(capture.name, result.results)
    inv.add_probe("probe.json", from_json(probes))
    report = build(inv)
    return {
        "scan table": table(result),
        "scan json": scan_json(result),
        "probe json": probes,
        "report html": to_html(report),
        "report md": to_markdown(report),
        "cbom": cbom.to_json(inv),
    }


CAPTURES = [Path(c["path"]) for c in cases()]


@pytest.mark.parametrize("capture", CAPTURES, ids=lambda p: p.stem)
def test_no_output_contains_key_material(capture: Path) -> None:
    data = capture.read_bytes()
    for name, text in everything(capture).items():
        assert leaks(text, data) == [], f"{name} contains bytes from {capture.name}"
        assert opaque_runs(text) == [], f"{name} contains a long opaque run"


def test_the_search_would_find_a_leak() -> None:
    """The check itself works: a slice of the capture, in any encoding, is found."""
    data = (EXAMPLES / "office.pcapng").read_bytes()
    secret = next(
        data[i : i + 32] for i in range(len(data) - 32) if len(set(data[i : i + 32])) > 24
    )
    for form in (secret.hex(), secret.hex().upper(), base64.b64encode(secret).decode()):
        assert leaks(f"group: {form}\n", data)


@pytest.mark.parametrize("capture", CAPTURES, ids=lambda p: p.stem)
def test_the_twin_file_holds_no_key_material(capture: Path, tmp_path: Path) -> None:
    db = tmp_path / "twin.db"
    with Twin(db) as twin:
        twin.add(sightings([capture]))
    with sqlite3.connect(db) as conn:
        dump = "\n".join(conn.iterdump())  # every value; blobs as X'hex'
    # Not opaque_runs: the twin keeps a SHA-256 of each sighting's own metadata
    # (to ignore duplicates), which is long hex by design and holds nothing secret.
    assert leaks(dump, capture.read_bytes()) == [], f"the twin holds bytes from {capture.name}"
