"""Build a ClientHello that offers groups but sends no key.

RFC 8446, 4.2.8: a client may send an empty key_share list. A TLS 1.3 server
then answers with a HelloRetryRequest naming the group it wants, which tells
us its choice without any key ever being made: no cryptography is
implemented here. A TLS 1.2 server ignores key_share and answers with its
ServerHello and ServerKeyExchange, which name the curve.
"""

import os
import struct

from twinlock.core.registry import TLS_GROUPS, Kind

# What a current browser offers, post-quantum first, then the classical curves.
FULL_OFFER = (0x11EC, 0x11EB, 0x11ED, 0x001D, 0x0017, 0x0018, 0x0019)
# Every standard post-quantum group, and nothing else.
PQ_ONLY_OFFER = tuple(code for code, g in TLS_GROUPS.items() if g.kind is Kind.PQ)

_CIPHER_SUITES = (
    0x1301, 0x1302, 0x1303,  # TLS 1.3
    0xC02B, 0xC02F, 0xC02C, 0xC030, 0xCCA9, 0xCCA8,  # TLS 1.2 ECDHE only
)  # fmt: skip
_SIGNATURE_ALGORITHMS = (
    0x0403, 0x0804, 0x0401, 0x0503, 0x0805, 0x0501, 0x0806, 0x0601,
    0x0807, 0x0808, 0x0904, 0x0905, 0x0906,  # Ed25519, Ed448, ML-DSA-44/65/87
)  # fmt: skip


def _u16(n: int) -> bytes:
    return struct.pack(">H", n)


def _vec16(data: bytes) -> bytes:
    return _u16(len(data)) + data


def _ext(kind: int, data: bytes) -> bytes:
    return _u16(kind) + _vec16(data)


def client_hello(groups: tuple[int, ...], sni: str | None) -> bytes:
    """A complete TLS record holding the ClientHello."""
    exts = b""
    if sni:
        name = sni.encode("ascii")
        exts += _ext(0, _vec16(b"\x00" + _vec16(name)))
    exts += _ext(10, _vec16(b"".join(_u16(g) for g in groups)))  # supported_groups
    exts += _ext(11, b"\x01\x00")  # ec_point_formats: uncompressed (TLS 1.2)
    exts += _ext(13, _vec16(b"".join(_u16(s) for s in _SIGNATURE_ALGORITHMS)))
    exts += _ext(43, b"\x04\x03\x04\x03\x03")  # supported_versions: 1.3, 1.2
    exts += _ext(45, b"\x01\x01")  # psk_key_exchange_modes: psk_dhe_ke
    exts += _ext(51, _vec16(b""))  # key_share: empty on purpose
    exts += _ext(0xFF01, b"\x00")  # renegotiation_info (TLS 1.2 servers want it)
    body = (
        b"\x03\x03"
        + os.urandom(32)  # random
        + b"\x20" + os.urandom(32)  # legacy_session_id (middlebox compatibility)
        + _vec16(b"".join(_u16(c) for c in _CIPHER_SUITES))
        + b"\x01\x00"  # compression: null
        + _vec16(exts)
    )  # fmt: skip
    handshake = b"\x01" + struct.pack(">I", len(body))[1:] + body
    return b"\x16\x03\x01" + _vec16(handshake)
