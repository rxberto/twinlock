"""Decode link, IP and transport headers down to TCP or UDP payloads.

Link types (tcpdump.org/linktypes.html): Ethernet with any number of VLAN tags,
BSD/macOS loopback (NULL and LOOP), raw IP, Linux cooked captures (SLL, SLL2).
IPv4 and IPv6 (with extension headers). Fragments other than the first are
skipped: handshakes are not sent fragmented in practice.
"""

import ipaddress
import socket
import struct
from dataclasses import dataclass
from functools import lru_cache

ETH_IPV4, ETH_IPV6 = 0x0800, 0x86DD
VLAN_TPIDS = {0x8100, 0x88A8, 0x9100, 0x9200}
AF_INET = 2
AF_INET6 = {10, 24, 28, 30}  # Linux, NetBSD/OpenBSD, FreeBSD, macOS

TCP_FIN, TCP_SYN, TCP_RST, TCP_ACK = 0x01, 0x02, 0x04, 0x10


@dataclass(frozen=True, slots=True)
class Packet:
    timestamp: float
    src: str
    dst: str
    protocol: int  # 6 TCP, 17 UDP
    sport: int
    dport: int
    payload: bytes
    seq: int = 0
    ack: int = 0
    flags: int = 0


def decode(linktype: int, data: bytes, timestamp: float) -> Packet | None:
    """Return the TCP or UDP packet inside a frame, or None if there is none."""
    try:
        ip = _link(linktype, data)
        return _ip(ip, timestamp) if ip else None
    except (struct.error, IndexError, ValueError):
        return None


def _link(linktype: int, data: bytes) -> bytes | None:
    if linktype == 1:  # Ethernet
        return _ethertype(data, 12)
    if linktype in (0, 108):  # NULL (host order), LOOP (network order)
        family = struct.unpack("<I" if linktype == 0 else ">I", data[:4])[0]
        if linktype == 0 and family > 0xFFFF:  # written by a big-endian host
            family = struct.unpack(">I", data[:4])[0]
        return data[4:] if family == AF_INET or family in AF_INET6 else None
    if linktype in (101, 12, 14, 228, 229):  # raw IP (12 and 14 on some BSDs)
        return data
    if linktype == 113:  # Linux SLL
        return _ethertype(data, 14)
    if linktype == 276:  # Linux SLL2
        return _ethertype(data, 0, payload_at=20)
    return None


def _ethertype(data: bytes, pos: int, payload_at: int | None = None) -> bytes | None:
    etype = struct.unpack(">H", data[pos : pos + 2])[0]
    start = payload_at if payload_at is not None else pos + 2
    while etype in VLAN_TPIDS:
        etype = struct.unpack(">H", data[start + 2 : start + 4])[0]
        start += 4
    return data[start:] if etype in (ETH_IPV4, ETH_IPV6) else None


def _ip(ip: bytes, timestamp: float) -> Packet | None:
    version = ip[0] >> 4
    if version == 4:
        ihl = (ip[0] & 0x0F) * 4
        total = struct.unpack(">H", ip[2:4])[0]
        frag = struct.unpack(">H", ip[6:8])[0]
        if ihl < 20 or frag & 0x1FFF or frag & 0x2000:  # later fragment, or more to come
            return None
        end = total if ihl <= total <= len(ip) else len(ip)  # 0 with segmentation offload
        proto = ip[9]
        src, dst = socket.inet_ntoa(ip[12:16]), socket.inet_ntoa(ip[16:20])
        return _transport(proto, ip[ihl:end], src, dst, timestamp)
    if version == 6:
        length = struct.unpack(">H", ip[4:6])[0]
        proto = ip[6]
        src, dst = _ipv6(bytes(ip[8:24])), _ipv6(bytes(ip[24:40]))
        end = 40 + length if 0 < length <= len(ip) - 40 else len(ip)
        pos = 40
        while proto in (0, 43, 44, 51, 60):
            if proto == 44:  # fragment header
                offset = struct.unpack(">H", ip[pos + 2 : pos + 4])[0]
                if offset & 0xFFF9:  # offset or "more fragments" set
                    return None
                proto, pos = ip[pos], pos + 8
            elif proto == 51:  # authentication header: length in 4-byte units
                proto, pos = ip[pos], pos + (ip[pos + 1] + 2) * 4
            else:
                proto, pos = ip[pos], pos + (ip[pos + 1] + 1) * 8
        return _transport(proto, ip[pos:end], src, dst, timestamp)
    return None


def _transport(proto: int, seg: bytes, src: str, dst: str, timestamp: float) -> Packet | None:
    if proto == 6 and len(seg) >= 20:
        sport, dport, seq, ack, off_flags = struct.unpack(">HHIIH", seg[:14])
        offset = (off_flags >> 12) * 4
        if offset < 20:
            return None
        return Packet(
            timestamp, src, dst, 6, sport, dport, seg[offset:], seq, ack, off_flags & 0x3F
        )
    if proto == 17 and len(seg) >= 8:
        sport, dport, length = struct.unpack(">HHH", seg[:6])
        end = length if 8 <= length <= len(seg) else len(seg)
        return Packet(timestamp, src, dst, 17, sport, dport, seg[8:end])
    return None


@lru_cache(maxsize=4096)
def _ipv6(raw: bytes) -> str:
    return str(ipaddress.IPv6Address(raw))
