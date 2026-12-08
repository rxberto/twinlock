"""Wireshark's tshark, a second opinion, agrees on every negotiated TLS group.

Slow and needs tshark. In CI, TWINLOCK_REQUIRE_TSHARK=1 turns a missing tshark
into a failure instead of a skip.
"""

import functools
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


FIELDS = (
    "tcp.stream",
    "udp.stream",
    "tls.handshake.extensions_key_share_group",
    "tls.handshake.server_named_curve",
)


@functools.cache
def tshark() -> tuple[str, tuple[str, ...]]:
    """The tshark binary and the options this version accepts."""
    binary = shutil.which("tshark")
    if binary is None:
        if os.environ.get("TWINLOCK_REQUIRE_TSHARK") == "1":
            pytest.fail("tshark is required in CI")
        pytest.skip("tshark not installed")
    known = subprocess.run(
        [binary, "-G", "fields"], capture_output=True, text=True, check=False
    ).stdout
    names = {line.split("\t")[2] for line in known.splitlines() if line.count("\t") >= 2}
    missing = [f for f in FIELDS if f not in names]
    if missing:
        pytest.fail(f"this tshark does not know the fields {missing}")
    prefs = subprocess.run(
        [binary, "-G", "defaultprefs"], capture_output=True, text=True, check=False
    ).stdout
    extra = ("-o", "tcp.reassemble_out_of_order:TRUE")
    return binary, extra if "tcp.reassemble_out_of_order" in prefs else ()


def tshark_groups(capture: str) -> list[int]:
    """Server-chosen groups, one per connection, as tshark decodes them."""
    binary, options = tshark()
    command = [
        binary, "-n", "-r", "-", *options,
        "-Y", "tls.handshake.type == 2 || tls.handshake.type == 12",
        "-T", "fields", "-E", "occurrence=a", "-E", "separator=|",
        *(arg for field in FIELDS for arg in ("-e", field)),
    ]  # fmt: skip
    # The capture goes in on stdin: Ubuntu's AppArmor profile for tshark does not
    # let it open files under the CI work folder.
    with (FIXTURES / capture).open("rb") as stdin:
        done = subprocess.run(command, stdin=stdin, capture_output=True, check=False)
    stdout, stderr = done.stdout.decode(), done.stderr.decode()
    assert done.returncode == 0, f"tshark failed ({done.returncode}): {stderr.strip()}"
    per_stream: dict[str, int] = {}
    for line in stdout.splitlines():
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
