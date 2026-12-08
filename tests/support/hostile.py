"""Build small hand-made captures for cases no real stack would produce.

These captures are hostile or broken on purpose. Tests on them check
properties (nothing judged, everything escaped), never values computed by
Twinlock's own reader.
"""

import struct
from pathlib import Path

SYN, ACK, FIN, RST, PSH = 2, 16, 1, 4, 8
CLIENT, SERVER = "192.0.2.10", "198.51.100.20"
HRR = bytes.fromhex("cf21ad74e59a6111be1d8c021e65b891c2a211167abb8c5e079e09e2c8a8339c")


def tcp(
    src: str, dst: str, sport: int, dport: int, seq: int, ack: int, flags: int, payload: bytes = b""
) -> bytes:
    header = struct.pack(
        ">HHIIBBHHH", sport, dport, seq % 2**32, ack % 2**32, 5 << 4, flags, 65535, 0, 0
    )
    total = 20 + len(header) + len(payload)
    ip = struct.pack(
        ">BBHHHBBH4s4s", 0x45, 0, total, 1, 0, 64, 6, 0,
        bytes(map(int, src.split("."))), bytes(map(int, dst.split("."))),
    )  # fmt: skip
    return b"\x02" * 6 + b"\x04" * 6 + b"\x08\x00" + ip + header + payload


def write_pcap(path: Path, frames: list[bytes], linktype: int = 1) -> Path:
    with path.open("wb") as f:
        f.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 262144, linktype))
        for i, frame in enumerate(frames):
            f.write(struct.pack("<IIII", 1_765_000_000 + i, 0, len(frame), len(frame)))
            f.write(frame)
    return path


def _ext(kind: int, data: bytes) -> bytes:
    return struct.pack(">HH", kind, len(data)) + data


def _v1(b: bytes) -> bytes:
    return bytes([len(b)]) + b


def _v2(b: bytes) -> bytes:
    return struct.pack(">H", len(b)) + b


def record(kind: int, body: bytes) -> bytes:
    return bytes([kind, 3, 3]) + _v2(body)


def _handshake(kind: int, body: bytes) -> bytes:
    return bytes([kind]) + struct.pack(">I", len(body))[1:] + body


def client_hello(sni: bytes, groups: tuple[int, ...] = (0x11EC, 0x1D)) -> bytes:
    exts = _ext(0, _v2(b"\x00" + _v2(sni)))
    exts += _ext(10, _v2(b"".join(struct.pack(">H", g) for g in groups)))
    exts += _ext(51, _v2(struct.pack(">H", groups[-1]) + _v2(b"\x11" * 32)))
    exts += _ext(43, _v1(b"\x03\x04"))
    body = b"\x03\x03" + b"\x22" * 32 + _v1(b"") + _v2(b"\x13\x01") + _v1(b"\x00") + _v2(exts)
    return record(22, _handshake(1, body))


def server_hello(group: int) -> bytes:
    exts = _ext(43, b"\x03\x04") + _ext(51, struct.pack(">H", group) + _v2(b"\x33" * 32))
    body = b"\x03\x03" + b"\x44" * 32 + _v1(b"") + b"\x13\x01" + b"\x00" + _v2(exts)
    return record(22, _handshake(2, body))


def kexinit(names: list[str]) -> bytes:
    listed = ",".join(names).encode()
    payload = bytes([20]) + b"\x55" * 16 + struct.pack(">I", len(listed)) + listed
    payload += (struct.pack(">I", 4) + b"none") * 9 + b"\x00" + b"\x00" * 4
    pad = 8 - ((len(payload) + 5) % 8)
    pad += 8 if pad < 4 else 0
    return struct.pack(">IB", len(payload) + pad + 1, pad) + payload + b"\x00" * pad
