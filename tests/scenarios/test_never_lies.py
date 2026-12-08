"""Without the server's answer, nothing may come out as pq or classical.

For every capture the generator also writes a copy with every packet the
server sent removed (noanswer_*). Calling one of those connections safe, or
even classical, would be inventing an answer nobody gave.
"""

from typing import Any

import pytest
from support.scenarios import FIXTURES, cases

from twinlock.scan import scan

STRIPPED = [c for c in cases() if c["name"].startswith("noanswer_")]


def test_every_capture_with_answers_has_a_stripped_copy() -> None:
    names = {c["name"] for c in cases()}
    no_copy = {"tcp_gap_serverhello", "tcp_midstream", "capture_truncated", "ssh_without_handshake"}
    with_answers = {
        c["name"]
        for c in cases()
        if not c["name"].startswith("noanswer_")
        and c["name"] not in no_copy
        and any(x["reason"] != "no_answer" for x in c["connections"])
    }
    assert {f"noanswer_{n}" for n in with_answers} <= names


@pytest.mark.parametrize("case", STRIPPED, ids=[c["name"] for c in STRIPPED])
def test_no_verdict_without_server(case: dict[str, Any]) -> None:
    results = scan(case["path"]).results
    assert results, "the client side alone must still be reported"
    for r in results:
        assert r.state == "unknown"
        assert r.group is None


def test_gap_where_the_server_hello_was_is_unknown() -> None:
    (r,) = scan(FIXTURES / "tcp_gap_serverhello.pcap").results
    assert r.state == "unknown"
