"""Read the SSH key exchange offers (RFC 4253, sections 4.2 and 7.1).

Each side sends an identification line ("SSH-2.0-...") and then, in the
clear, a KEXINIT packet listing the key exchange methods it accepts. The
method used is the first one in the client's list that the server also lists.
"""

import struct
from dataclasses import dataclass

from twinlock.sensor.registry import ssh_is_marker

MSG_KEXINIT = 20


@dataclass(frozen=True, slots=True)
class KexInit:
    version: str  # protocol version from the identification line, e.g. "2.0"
    kex: tuple[str, ...]


def looks_like_ssh(stream: bytes) -> bool:
    return stream.startswith(b"SSH-") or b"\r\nSSH-" in stream[:1024]


def parse(stream: bytes) -> KexInit | None:
    """The KEXINIT sent on one direction of a connection, or None if not (fully) seen."""
    start = stream.find(b"SSH-")
    if start < 0:
        return None
    end = stream.find(b"\n", start)
    if end < 0 or end - start > 255:
        return None
    ident = stream[start:end].rstrip(b"\r").decode("ascii", "replace")
    version = ident[4:].split("-", 1)[0]
    pos = end + 1
    if len(stream) < pos + 6:
        return None
    packet_length, padding = struct.unpack(">IB", stream[pos : pos + 5])
    if packet_length < 1 + padding or packet_length > 35000:
        return None
    payload = stream[pos + 5 : pos + 4 + packet_length - padding]
    if len(stream) < pos + 4 + packet_length or not payload or payload[0] != MSG_KEXINIT:
        return None
    body = payload[17:]  # message type, 16-byte cookie
    if len(body) < 4:
        return None
    (size,) = struct.unpack(">I", body[:4])
    if size > len(body) - 4:
        return None
    names = body[4 : 4 + size].decode("ascii", "replace")
    return KexInit(version, tuple(n for n in names.split(",") if n))


def negotiate(client: KexInit, server: KexInit) -> str | None:
    """RFC 4253 7.1: the first client method the server also supports."""
    offered = set(server.kex)
    for name in client.kex:
        if not ssh_is_marker(name) and name in offered:
            return name
    return None
