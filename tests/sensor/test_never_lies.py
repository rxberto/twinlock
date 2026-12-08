"""Without the server's answer, nothing may come out as pq or classical.

For every capture the generator also writes a copy with every packet the
server sent removed (noanswer_*). Calling one of those connections safe, or
even classical, would be inventing an answer nobody gave.
"""

from typing import Any

import pytest
from conftest import FIXTURES, cases

from twinlock.sensor.scan import scan

STRIPPED = [c for c in cases() if c["name"].startswith("noanswer_")]


def test_every_capture_with_answers_has_a_stripped_copy() -> None:
    names = {c["name"] for c in cases()}
    with_answers = {
        n
        for n in names
        if not n.startswith("noanswer_")
        and n not in {"tls_no_answer", "tcp_gap_serverhello", "tcp_midstream", "capture_truncated"}
    }
    assert {f"noanswer_{n}" for n in with_answers} <= names


@pytest.mark.parametrize("case", STRIPPED, ids=[c["name"] for c in STRIPPED])
def test_no_verdict_without_server(case: dict[str, Any]) -> None:
    results = scan(FIXTURES / case["capture"]).results
    assert results, "the client side alone must still be reported"
    for r in results:
        assert r.state == "unknown"
        assert r.group is None


def test_gap_where_the_server_hello_was_is_unknown() -> None:
    (r,) = scan(FIXTURES / "tcp_gap_serverhello.pcap").results
    assert r.state == "unknown"
