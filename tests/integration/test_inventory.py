"""Captures and probes join into one inventory; the CBOM validates against CycloneDX 1.6."""

import json
from pathlib import Path

import pytest
from cyclonedx.schema import SchemaVersion
from cyclonedx.validation.json import JsonStrictValidator
from support.probes import intranet_probe
from support.scenarios import EXAMPLES

from twinlock.adapters import cbom
from twinlock.adapters.probe.output import from_json
from twinlock.adapters.probe.output import to_json as probe_json
from twinlock.core.inventory import Inventory, needs_change
from twinlock.scan import scan

OFFICE = EXPECTED = json.loads((EXAMPLES / "office.json").read_text(encoding="utf-8"))


def office_inventory() -> Inventory:
    inv = Inventory()
    inv.add_scan("office.pcapng", scan(EXAMPLES / "office.pcapng").results)
    inv.add_probe("probe.json", from_json(probe_json([intranet_probe()])))
    return inv


def test_one_asset_per_service_whatever_the_sources() -> None:
    inv = office_inventory()
    servers = {(c["server"], c["port"]) for c in EXPECTED["connections"]}
    assert len(inv.assets) == len(servers)
    intranet = inv.assets[("198.51.100.10", "tcp", 443)]
    assert intranet.sources == {"office.pcapng", "probe.json"}
    assert intranet.state == "pq"
    assert intranet.certificate_state == "classical"  # two axes, shown apart


def test_classical_services_come_first() -> None:
    ordered = office_inventory().ordered()
    states = [a.state for a in ordered]
    assert states == sorted(states, key=["classical", "unknown", "pq"].index)
    assert ordered[0].state == "classical"


def test_what_needs_changing() -> None:
    inv = office_inventory()
    expected = {
        (c["server"], c["port"])
        for c in EXPECTED["connections"]
        if c["state"] == "classical" or c["reason"] == "failed"
    }
    assert {(a.address, a.port) for a in inv.assets.values() if needs_change(a)} == expected


@pytest.mark.parametrize("version", [SchemaVersion.V1_6])
def test_the_cbom_validates_against_the_official_schema(version: SchemaVersion) -> None:
    text = cbom.to_json(office_inventory())
    errors = JsonStrictValidator(version).validate_str(text)
    assert errors is None, errors
    doc = json.loads(text)
    assert doc["specVersion"] == "1.6"
    names = {c["name"] for c in doc["components"]}
    assert {"X25519MLKEM768", "x25519", "ecdsa-with-SHA256", "CN=intranet.example"} <= names
    mlkem = next(c for c in doc["components"] if c["name"] == "X25519MLKEM768")
    assert mlkem["cryptoProperties"]["algorithmProperties"]["nistQuantumSecurityLevel"] == 3


def test_the_cbom_says_what_cyclonedx_cannot(tmp_path: Path) -> None:
    doc = json.loads(cbom.to_json(office_inventory()))
    tls = next(c for c in doc["components"] if c["name"] == "TLS 198.51.100.10:443")
    props = {p["name"]: p["value"] for p in tls["properties"]}
    assert props["twinlock:key_exchange_state"] == "pq"
    assert props["twinlock:connections_seen_origin"] == "measured"
