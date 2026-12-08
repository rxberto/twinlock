"""The probe against local servers whose configuration we know (tools/testservers).

The expected answers come from each Go server's configuration, never from
Twinlock. Needs Go; CI sets TWINLOCK_REQUIRE_GO=1 so a missing Go fails there.
"""

import json
import os
import shutil
import ssl
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from support.secrets import leaks, opaque_runs

from twinlock.adapters import cbom
from twinlock.adapters.inventory_report import build, to_html, to_markdown
from twinlock.adapters.probe.output import from_json
from twinlock.adapters.probe.output import to_json as probe_json
from twinlock.adapters.probe.run import probe_all
from twinlock.core.inventory import Inventory
from twinlock.core.probe import ProbeResult
from twinlock.core.targets import Endpoint

SERVERS = Path(__file__).resolve().parents[2] / "tools" / "testservers"
pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def servers() -> Iterator[dict[str, Any]]:
    go = shutil.which("go")
    if go is None:
        if os.environ.get("TWINLOCK_REQUIRE_GO"):
            pytest.fail("Go is required here (TWINLOCK_REQUIRE_GO) but is not installed")
        pytest.skip("Go is not installed")
    proc = subprocess.Popen(
        [go, "run", "."], cwd=SERVERS, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    )
    assert proc.stdout is not None
    assert proc.stdin is not None
    try:
        yield json.loads(proc.stdout.readline())
    finally:
        proc.stdin.close()
        proc.wait(timeout=30)


@pytest.fixture(scope="module")
def results(servers: dict[str, Any]) -> dict[str, ProbeResult]:
    endpoints = [Endpoint(servers["host"], s["port"], None) for s in servers["servers"]]
    found = probe_all(endpoints, timeout=3.0)
    return {s["name"]: r for s, r in zip(servers["servers"], found, strict=True)}


def _cases() -> list[str]:
    return ["pq_default", "pq_p256_only", "classical", "tls12_only", "silent", "expired_cert"]


@pytest.mark.parametrize("name", _cases())
def test_probe_matches_the_server_configuration(
    name: str, servers: dict[str, Any], results: dict[str, ProbeResult]
) -> None:
    want = next(s for s in servers["servers"] if s["name"] == name)
    got = results[name]
    assert (got.state, got.reason, got.group) == (want["state"], want["reason"], want["group"])
    assert (got.tls13, got.tls12, got.pq_supported) == (
        want["tls13"],
        want["tls12"],
        want["pq_supported"],
    )
    cert = want["certificate"]
    if cert is None:
        assert got.certificates == []
        return
    leaf = got.certificates[0]
    assert (leaf.key_algorithm, leaf.key_size, leaf.signature_algorithm) == (
        cert["key_algorithm"],
        cert["key_size"],
        cert["signature_algorithm"],
    )
    assert leaf.not_after == cert["not_after"]
    assert leaf.expired == cert["expired"]
    assert got.certificate_state == "classical"


def test_every_answer_is_kept(results: dict[str, ProbeResult]) -> None:
    assert all(len(r.answers) == 2 for r in results.values())


def test_the_configured_set_is_complete(servers: dict[str, Any]) -> None:
    assert [s["name"] for s in servers["servers"]] == _cases()


def test_no_output_contains_the_certificates(
    servers: dict[str, Any], results: dict[str, ProbeResult]
) -> None:
    """Certificate bodies, public keys and signatures never reach a file."""
    inventory = Inventory()
    probes = probe_json(list(results.values()))
    inventory.add_probe("probe.json", from_json(probes))
    report = build(inventory)
    texts = [probes, to_html(report), to_markdown(report), cbom.to_json(inventory)]
    for server in servers["servers"]:
        if server["certificate"] is None:
            continue
        pem = ssl.get_server_certificate((servers["host"], server["port"]), timeout=3)
        der = ssl.PEM_cert_to_DER_cert(pem)
        for text in texts:
            assert leaks(text, der) == [], server["name"]
            assert opaque_runs(text) == [], server["name"]
