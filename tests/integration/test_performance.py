"""A 100 MB capture is read in under 60 s with under 300 MB of memory, and 1 GB
of nothing but handshakes in under 10 minutes with under 1 GB (phase 9).

The capture is built here: 4,000 copies of a real hybrid handshake (each on
its own client port) plus bulk transfers that fill the rest. The scan runs in
a separate process so its peak memory can be measured.
"""

import struct
import subprocess
import sys
import time
from pathlib import Path

import pytest
from support.scenarios import FIXTURES

SIZE = 100 * 1024 * 1024
SCRIPT = """
import resource, sys
from pathlib import Path
from twinlock.scan import scan
result = scan(Path(sys.argv[1]))
peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
peak_mb = peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024
counts = {s: sum(r.state == s for r in result.results) for s in ("pq", "classical", "unknown")}
print(len(result.results), counts["pq"], round(peak_mb))
"""


def handshake_frames() -> list[bytes]:
    """Frames of tls13_hybrid.pcapng: plain Ethernet + IPv4 + TCP, written by the generator."""
    data = (FIXTURES / "tls13_hybrid.pcapng").read_bytes()
    frames, pos = [], 0
    while pos < len(data):
        kind, length = struct.unpack("<II", data[pos : pos + 8])
        if kind == 6:
            captured = struct.unpack("<I", data[pos + 20 : pos + 24])[0]
            frames.append(data[pos + 28 : pos + 28 + captured])
        pos += length
    return frames


def write_capture(path: Path) -> int:
    frames = handshake_frames()
    record = struct.Struct("<IIII")
    connections = 0
    with path.open("wb") as f:
        f.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 262144, 1))
        written, ts = 24, 1_765_000_000
        for i in range(4000):
            port = struct.pack(">H", 10000 + i)
            for frame in frames:
                b = bytearray(frame)
                client_to_server = b[34:36] == frames[0][34:36]
                b[34 if client_to_server else 36 : 36 if client_to_server else 38] = port
                f.write(record.pack(ts, i % 1_000_000, len(b), len(b)))
                f.write(b)
                written += 16 + len(b)
            connections += 1
        bulk = bytearray(frames[3])  # a client data segment, reused as filler
        bulk[34:36] = struct.pack(">H", 9999)
        payload = bytes(range(256)) * 6
        filler = bytes(bulk[:54]) + payload[:1400]
        seq = 0
        while written < SIZE:
            b = bytearray(filler)
            b[38:42] = struct.pack(">I", seq)
            seq = (seq + 1400) % (1 << 32)
            f.write(record.pack(ts, 0, len(b), len(b)))
            f.write(b)
            written += 16 + len(b)
    return connections


@pytest.mark.slow
def test_100_mb_in_under_60_seconds_and_300_mb(tmp_path: Path) -> None:
    capture = tmp_path / "big.pcap"
    connections = write_capture(capture)
    assert capture.stat().st_size >= SIZE

    start = time.monotonic()
    out = subprocess.run(
        [sys.executable, "-c", SCRIPT, str(capture)], capture_output=True, text=True, check=True
    ).stdout.split()
    elapsed = time.monotonic() - start

    found, pq, peak_mb = (int(x) for x in out)
    assert found == connections
    assert pq == connections
    assert elapsed < 60, f"took {elapsed:.1f} s"
    assert peak_mb < 300, f"peak memory {peak_mb} MB"


def write_syn_flood(path: Path) -> int:
    """100 MB of SYNs that nobody answers: a port scan, one connection each."""
    syn = bytearray(handshake_frames()[0])  # the client's SYN
    record = struct.Struct("<IIII")
    count = 0
    with path.open("wb") as f:
        f.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 262144, 1))
        written = 24
        while written < SIZE:
            b = bytearray(syn)
            b[26:30] = struct.pack(">I", 0xC6336400 + count // 65536 % 256)  # 198.51.100.x
            b[34:36] = struct.pack(">H", 1024 + count % 64000)
            f.write(record.pack(1_765_000_000, 0, len(b), len(b)))
            f.write(b)
            written += 16 + len(b)
            count += 1
    return count


@pytest.mark.slow
def test_a_port_scan_does_not_exhaust_memory(tmp_path: Path) -> None:
    capture = tmp_path / "syn.pcap"
    write_syn_flood(capture)
    start = time.monotonic()
    done = subprocess.run(
        [sys.executable, "-c", SCRIPT, str(capture)], capture_output=True, text=True, check=True
    )
    elapsed = time.monotonic() - start
    _, _, peak_mb = (int(x) for x in done.stdout.split())
    assert elapsed < 60, f"took {elapsed:.1f} s"
    assert peak_mb < 300, f"peak memory {peak_mb} MB"


GIGABYTE = 1024 * 1024 * 1024


def write_handshakes(path: Path, size: int) -> int:
    """Only handshakes, each its own connection (one client port and address each)."""
    frames = handshake_frames()
    record = struct.Struct("<IIII")
    count = 0
    with path.open("wb") as f:
        f.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 262144, 1))
        written = 24
        while written < size:
            port = struct.pack(">H", 1024 + count % 64000)
            client = struct.pack(">I", 0xC6336400 + count // 64000 % 256)  # 198.51.100.x
            for frame in frames:
                b = bytearray(frame)
                if b[34:36] == frames[0][34:36]:  # client to server
                    b[26:30], b[34:36] = client, port
                else:
                    b[30:34], b[36:38] = client, port
                stamp = 1_765_000_000 + count // 1000
                f.write(record.pack(stamp, count % 1_000_000, len(b), len(b)))
                f.write(b)
                written += 16 + len(b)
            count += 1
    return count


@pytest.mark.slow
def test_1_gb_of_handshakes_in_under_10_minutes_and_1_gb(tmp_path: Path) -> None:
    capture = tmp_path / "gigabyte.pcap"
    try:
        connections = write_handshakes(capture, GIGABYTE)
        start = time.monotonic()
        out = subprocess.run(
            [sys.executable, "-c", SCRIPT, str(capture)], capture_output=True, text=True, check=True
        ).stdout.split()
        elapsed = time.monotonic() - start
    finally:
        capture.unlink(missing_ok=True)  # pytest keeps old temporary folders
    found, pq, peak_mb = (int(x) for x in out)
    assert connections > 200_000
    assert found == connections
    assert pq == connections
    assert elapsed < 600, f"took {elapsed:.1f} s"
    assert peak_mb < 1024, f"peak memory {peak_mb} MB"
