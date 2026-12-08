"""Probe files: they follow docs/schema/probe-v1.json, and broken ones are refused."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from support.probes import intranet_probe
from support.scenarios import EXAMPLES

from twinlock.adapters.probe.output import ProbeFileError, from_json, to_json
from twinlock.core.probe import ProbeResult

SCHEMA = json.loads(
    (Path(__file__).resolve().parents[2] / "docs" / "schema" / "probe-v1.json").read_text()
)


def test_output_follows_the_schema() -> None:
    unresolved = ProbeResult(host="gone.example", port=443, sni="gone.example")
    doc = json.loads(to_json([intranet_probe(), unresolved]))
    jsonschema.Draft202012Validator(SCHEMA).validate(doc)
    endpoint = SCHEMA["properties"]["endpoints"]["items"]
    assert set(doc["endpoints"][0]) == set(endpoint["required"])


def test_round_trip() -> None:
    back = from_json(to_json([intranet_probe()]))[0]
    assert back.state == "pq"
    assert back.certificates == intranet_probe().certificates


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda e: e.update(state="secure"), "unknown state"),
        (lambda e: e.update(certificate_state=None), "certificate_state has the wrong type"),
        (lambda e: e["certificates"][0].update(state="ok"), "certificate state"),
        (lambda e: e.update(reason="trust me"), "unknown reason"),
        (lambda e: e.update(port=70000), "out of range"),
        (lambda e: e.update(port="https"), "port has the wrong type"),
        (lambda e: e.update(address=["198.51.100.10"]), "address has the wrong type"),
        (lambda e: e["certificates"][0].update(private_key="x"), "unexpected field"),
        (lambda e: e.update(traffic="GET /"), "unexpected field"),
        (lambda e: e.pop("state"), "not a valid probe file"),
        (lambda e: e.update(tls13="no"), "tls13 has the wrong type"),
        (lambda e: e.update(sni=7), "sni has the wrong type"),
        (lambda e: e.update(group=4588), "group has the wrong type"),
        (lambda e: e.update(port=True), "port has the wrong type"),
        (lambda e: e.update(group_code=70000), "group_code out of range"),
        (lambda e: e.update(errors="boom"), "errors must be a list"),
        (lambda e: e["certificates"][0].update(subject=1), "subject has the wrong type"),
        (lambda e: e["certificates"][0].update(not_after="tomorrow"), "not a date"),
        (lambda e: e["certificates"][0].update(expired="yes"), "expired has the wrong type"),
        (lambda e: e.update(certificates={"a": 1}), "certificates must be a list"),
    ],
)
def test_hand_edited_files_are_refused(
    change: Callable[[dict[str, Any]], object], message: str
) -> None:
    doc = json.loads(to_json([intranet_probe()]))
    change(doc["endpoints"][0])
    with pytest.raises(ProbeFileError, match=message):
        from_json(json.dumps(doc))


@pytest.mark.parametrize("text", ["", "[]", "{}", '{"kind": "probe", "schema_version": 2}'])
def test_not_a_probe_file(text: str) -> None:
    with pytest.raises(ProbeFileError):
        from_json(text)


def test_the_example_probe_file_is_current() -> None:
    """examples/probe.json is hand-made (synthetic), and still loads."""
    text = (EXAMPLES / "probe.json").read_text(encoding="utf-8")
    assert json.loads(text)["endpoints"] == json.loads(to_json([intranet_probe()]))["endpoints"]
    jsonschema.Draft202012Validator(SCHEMA).validate(json.loads(text))
