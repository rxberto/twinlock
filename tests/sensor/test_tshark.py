"""Wireshark's tshark, a second opinion, agrees on every negotiated TLS group.

Slow and needs tshark. In CI, TWINLOCK_REQUIRE_TSHARK=1 turns a missing tshark
into a failure instead of a skip.
"""

import os
import shutil
import subprocess
from typing import Any

import pytest
from conftest import FIXTURES, cases

from twinlock.sensor.scan import scan

TLS_CASES = [
    c
    for c in cases()
    if any(conn["protocol"] in ("tls", "quic") and conn["group_code"] for conn in c["connections"])
]


def tshark_groups(capture: str) -> list[int]:
    """Server-chosen groups, one per connection, as tshark decodes them."""
    tshark = shutil.which("tshark")
    if tshark is None:
        if os.environ.get("TWINLOCK_REQUIRE_TSHARK") == "1":
            pytest.fail("tshark is required in CI")
        pytest.skip("tshark not installed")
    out = subprocess.run(
        [
            tshark, "-n", "-r", str(FIXTURES / capture),
            "-o", "tcp.reassemble_out_of_order:TRUE",
            "-Y", "tls.handshake.type == 2 || tls.handshake.type == 12",
            "-T", "fields", "-E", "occurrence=a", "-E", "separator=|",
            "-e", "tcp.stream", "-e", "udp.stream",
            "-e", "tls.handshake.extensions_key_share_group",
            "-e", "tls.handshake.server_named_curve",
        ],
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    per_stream: dict[str, int] = {}
    for line in out.splitlines():
        tcp, udp, share, curve = [*line.split("|"), "", "", ""][:4]
        values = [v for v in (share + "," + curve).split(",") if v]
        if values:  # a HelloRetryRequest has no key share; the later ServerHello wins
            per_stream[tcp or "u" + udp] = int(values[-1], 0)
    return list(per_stream.values())


@pytest.mark.slow
@pytest.mark.parametrize("case", TLS_CASES, ids=[c["name"] for c in TLS_CASES])
def test_tshark_agrees(case: dict[str, Any]) -> None:
    ours = [r.group_code for r in scan(FIXTURES / case["capture"]).results if r.group_code]
    assert tshark_groups(case["capture"]) == ours
