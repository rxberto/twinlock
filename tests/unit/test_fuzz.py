"""Damaged captures never crash or hang the reader.

Hypothesis takes real fixtures and breaks them at random: flipped bytes,
cut-offs, inserted junk, swapped packets' worth of bytes. The scan must
finish quickly and return a result (or a clean CaptureError when not even the
file header survives).
"""

import contextlib
import signal
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from support.scenarios import FIXTURES

from twinlock.adapters.capture.files import CaptureError
from twinlock.scan import scan

SOURCES = sorted(p for p in FIXTURES.iterdir() if p.suffix in (".pcap", ".pcapng"))
BLOBS = [p.read_bytes() for p in SOURCES]


@contextmanager
def time_limit(seconds: int) -> Iterator[None]:
    def boom(signum: int, frame: object) -> None:
        raise TimeoutError("scan hung")

    old = signal.signal(signal.SIGALRM, boom)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


@st.composite
def damaged(draw: st.DrawFn) -> bytes:
    data = bytearray(draw(st.sampled_from(BLOBS)))
    for _ in range(draw(st.integers(1, 8))):
        action = draw(st.sampled_from(["flip", "cut", "insert", "zero", "copy"]))
        pos = draw(st.integers(0, max(len(data) - 1, 0)))
        if action == "flip" and data:
            data[pos] ^= draw(st.integers(1, 255))
        elif action == "cut":
            del data[pos:]
        elif action == "insert":
            data[pos:pos] = draw(st.binary(min_size=1, max_size=64))
        elif action == "zero":
            data[pos : pos + draw(st.integers(1, 32))] = b"\x00" * 4
        elif action == "copy" and data:
            size = draw(st.integers(1, 200))
            src = draw(st.integers(0, max(len(data) - size, 0)))
            data[pos:pos] = data[src : src + size]
    return bytes(data)


@settings(
    max_examples=500,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(blob=damaged())
def test_damaged_capture_never_crashes(blob: bytes) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "damaged.pcap"
        path.write_bytes(blob)
        with time_limit(5):
            try:
                result = scan(path)
            except CaptureError:
                return
    for r in result.results:
        assert r.state in {"pq", "classical", "unknown"}


@settings(max_examples=200, deadline=None, derandomize=True)
@given(header=st.sampled_from([b"\xd4\xc3\xb2\xa1", b"\x0a\x0d\x0d\x0a\x1c\x00\x00\x00"]),
       body=st.binary(max_size=4096))  # fmt: skip
def test_random_bytes_after_a_valid_magic(header: bytes, body: bytes) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "random.pcap"
        path.write_bytes(header + body)
        with time_limit(5), contextlib.suppress(CaptureError):
            scan(path)
