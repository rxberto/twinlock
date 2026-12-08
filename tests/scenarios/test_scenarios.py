"""Every synthetic capture gives exactly what the Go generator says it should.

The expected values come from how each connection was configured and from
Go's own tls.ConnectionState, not from Twinlock (see tools/fixtures).
"""

from dataclasses import asdict
from typing import Any

import pytest
from support.scenarios import FIELDS, cases

from twinlock.scan import scan

CASES = cases()

REQUIRED = {
    "tls13_hybrid",
    "tls13_server_refuses",
    "tls13_client_classical",
    "tls13_hrr_pq",
    "tls13_hrr_classical",
    "tls12_ecdhe",
    "tls12_rsa",
    "tls13_resumed",
    "tls_no_answer",
    "tcp_out_of_order",
    "tcp_duplicates",
    "tcp_seq_wraparound",
    "capture_truncated",
    "link_ipv6",
    "link_vlan",
    "ssh_pq",
    "ssh_server_classical",
    "quic_pq",
    "quic_classical",
    # Situations a migration runs into: the server answers with an alert, a
    # device drops an offer that needs two packets, the client's order wins.
    "tls_failed_no_common_group",
    "tls_failed_version",
    "tls_large_hello_dropped",
    "tls_small_hello_dropped",
    "ssh_client_prefers_classical",
    "ssh_without_handshake",
    "tcp_reuse_without_syn",
    "tcp_synack_other_syn",
    "office",
}


def test_every_case_in_the_phase_plan_has_a_capture() -> None:
    assert {c["name"] for c in CASES} >= REQUIRED


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_capture_matches_expected(case: dict[str, Any]) -> None:
    result = scan(case["path"])
    got = [{k: asdict(r)[k] for k in FIELDS} for r in result.results]
    assert got == case["connections"]


def test_fixtures_are_small_and_synthetic() -> None:
    documentation = ("192.0.2.", "198.51.100.", "203.0.113.", "2001:db8:")
    for case in CASES:
        assert (case["path"]).stat().st_size < 200_000
        for conn in case["connections"]:
            assert conn["client"].startswith(documentation)
            assert conn["server"].startswith(documentation)
            if conn["sni"]:
                assert conn["sni"].endswith(".example")
