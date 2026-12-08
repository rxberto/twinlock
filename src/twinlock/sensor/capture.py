"""Read pcap and pcapng files without third-party code.

Formats: pcap (draft-ietf-opsawg-pcap) with micro- or nanosecond timestamps in
either byte order, and pcapng (draft-ietf-opsawg-pcapng) with any number of
sections and interfaces. Packets are yielded one by one, so memory stays flat
whatever the size of the file. A file cut short ends the iteration and sets
`truncated`; it never raises.
"""

import struct
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

PCAP_MAGICS = {
    b"\xd4\xc3\xb2\xa1": ("<", 1_000_000),
    b"\xa1\xb2\xc3\xd4": (">", 1_000_000),
    b"\x4d\x3c\xb2\xa1": ("<", 1_000_000_000),
    b"\xa1\xb2\x3c\x4d": (">", 1_000_000_000),
}
PCAPNG_SHB = b"\x0a\x0d\x0d\x0a"
MAX_PACKET = 0x40000 * 4  # far above any real snaplen: anything bigger is corruption
MAX_BLOCK = 16 * 1024 * 1024


class CaptureError(Exception):
    """The file is not a capture we can read."""


@dataclass(frozen=True, slots=True)
class Frame:
    timestamp: float
    linktype: int
    data: bytes


class Capture:
    """Iterate over the frames of a capture file."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.truncated = False
        self.frames_read = 0

    def __iter__(self) -> Iterator[Frame]:
        with self.path.open("rb") as f:
            magic = f.read(4)
            if magic in PCAP_MAGICS:
                yield from self._pcap(f, magic)
            elif magic == PCAPNG_SHB:
                yield from self._pcapng(f, magic)
            else:
                raise CaptureError(f"{self.path.name}: not a pcap or pcapng file")

    def _read(self, f: BinaryIO, n: int) -> bytes | None:
        data = f.read(n)
        if len(data) < n:
            if data:
                self.truncated = True
            return None
        return data

    def _pcap(self, f: BinaryIO, magic: bytes) -> Iterator[Frame]:
        order, units = PCAP_MAGICS[magic]
        header = self._read(f, 20)
        if header is None:
            self.truncated = True
            return
        linktype = struct.unpack(order + "I", header[16:20])[0] & 0x0FFFFFFF
        record = struct.Struct(order + "IIII")
        while True:
            raw = self._read(f, 16)
            if raw is None:
                return
            seconds, fraction, captured, _original = record.unpack(raw)
            if captured > MAX_PACKET:
                self.truncated = True  # corrupt length: stop rather than read garbage
                return
            data = self._read(f, captured)
            if data is None:
                self.truncated = True
                return
            self.frames_read += 1
            yield Frame(seconds + fraction / units, linktype, data)

    def _pcapng(self, f: BinaryIO, first: bytes) -> Iterator[Frame]:
        interfaces: list[tuple[int, float]] = []  # (linktype, seconds per tick)
        order = "<"
        block_type: bytes | None = first
        while True:
            if block_type is None:
                block_type = self._read(f, 4)
                if block_type is None:
                    return
            head = self._read(f, 4)
            if head is None:
                self.truncated = True
                return
            if block_type == PCAPNG_SHB:
                body_start = self._read(f, 4)
                if body_start is None:
                    self.truncated = True
                    return
                if body_start == b"\x4d\x3c\x2b\x1a":
                    order = "<"
                elif body_start == b"\x1a\x2b\x3c\x4d":
                    order = ">"
                else:
                    raise CaptureError(f"{self.path.name}: bad pcapng byte-order magic")
                interfaces = []
                length = struct.unpack(order + "I", head)[0]
                rest = length - 12
            else:
                length = struct.unpack(order + "I", head)[0]
                rest = length - 8
            if length < 12 or length % 4 or length > MAX_BLOCK:
                self.truncated = True
                return
            body = self._read(f, rest)
            if body is None:
                self.truncated = True
                return
            kind = struct.unpack(order + "I", block_type)[0]
            block_type = None
            content = body[:-4]  # drop the trailing length copy
            if kind == 0x0A0D0D0A:
                continue
            if kind == 1:
                interfaces.append(_interface(content, order))
            elif kind in (6, 2):  # enhanced packet, obsolete packet
                frame = _packet(content, order, interfaces, enhanced=kind == 6)
                if frame is not None:
                    self.frames_read += 1
                    yield frame
            elif kind == 3 and interfaces and len(content) >= 4:  # simple packet: interface 0
                original = struct.unpack(order + "I", content[:4])[0]
                self.frames_read += 1
                yield Frame(0.0, interfaces[0][0], content[4 : 4 + original])


def _interface(content: bytes, order: str) -> tuple[int, float]:
    if len(content) < 8:
        return (-1, 1e-6)
    linktype = struct.unpack(order + "H", content[:2])[0]
    tick = 1e-6
    pos = 8
    while pos + 4 <= len(content):
        code, size = struct.unpack(order + "HH", content[pos : pos + 4])
        value = content[pos + 4 : pos + 4 + size]
        if code == 0:
            break
        if code == 9 and size >= 1:  # if_tsresol
            res = value[0]
            tick = 2.0 ** -(res & 0x7F) if res & 0x80 else 10.0 ** -(res & 0x7F)
        pos += 4 + size + (-size % 4)
    return (linktype, tick)


def _packet(
    content: bytes, order: str, interfaces: list[tuple[int, float]], *, enhanced: bool
) -> Frame | None:
    if enhanced:
        if len(content) < 20:
            return None
        iface, high, low, captured, _original = struct.unpack(order + "IIIII", content[:20])
        start = 20
    else:
        if len(content) < 20:
            return None
        iface, _drops, high, low, captured, _original = struct.unpack(
            order + "HHIIII", content[:20]
        )
        start = 20
    if iface >= len(interfaces) or captured > len(content) - start:
        return None
    linktype, tick = interfaces[iface]
    return Frame(((high << 32) | low) * tick, linktype, content[start : start + captured])
