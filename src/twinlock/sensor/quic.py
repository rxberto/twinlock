"""Read the TLS handshake inside QUIC Initial packets.

Initial packets are encrypted, but with keys anyone can compute from the
connection ID the client chose (RFC 9001, section 5.2; RFC 9369 for QUIC v2).
Decrypting them reveals the ClientHello and ServerHello, nothing else: the
rest of the connection uses keys we never have. AES and HKDF come from the
`cryptography` library; we only build the inputs.
"""

import struct
from dataclasses import dataclass, field

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.hmac import HMAC
from cryptography.hazmat.primitives.kdf.hkdf import HKDFExpand

VERSION_1, VERSION_2 = 0x00000001, 0x6B3343CF
SALTS = {
    VERSION_1: bytes.fromhex("38762cf7f55934b34d179ae6a4c80cadccbb7f0a"),
    VERSION_2: bytes.fromhex("0dede3def700a6db819381be6e269dcbf9bd2ed9"),
}
LABELS = {VERSION_1: "quic", VERSION_2: "quicv2"}
INITIAL_TYPE = {VERSION_1: 0, VERSION_2: 1}
RETRY_TYPE = {VERSION_1: 3, VERSION_2: 0}
NAMES = {VERSION_1: "QUIC v1", VERSION_2: "QUIC v2"}


def _hkdf_extract(salt: bytes, ikm: bytes) -> bytes:
    """HKDF-Extract (RFC 5869) is HMAC-SHA256 keyed with the salt."""
    h = HMAC(salt, SHA256())
    h.update(ikm)
    return h.finalize()


def _expand_label(secret: bytes, label: str, length: int) -> bytes:
    """HKDF-Expand-Label from TLS 1.3 (RFC 8446, 7.1) with an empty context."""
    full = b"tls13 " + label.encode()
    info = struct.pack(">HB", length, len(full)) + full + b"\x00"
    return HKDFExpand(SHA256(), length, info).derive(secret)


@dataclass(frozen=True, slots=True)
class Keys:
    key: bytes
    iv: bytes
    hp: bytes


def initial_keys(version: int, dcid: bytes, *, server: bool) -> Keys:
    initial = _hkdf_extract(SALTS[version], dcid)
    secret = _expand_label(initial, "server in" if server else "client in", 32)
    prefix = LABELS[version]
    return Keys(
        _expand_label(secret, f"{prefix} key", 16),
        _expand_label(secret, f"{prefix} iv", 12),
        _expand_label(secret, f"{prefix} hp", 16),
    )


def _varint(data: bytes, pos: int) -> tuple[int, int]:
    first = data[pos]
    size = 1 << (first >> 6)
    if pos + size > len(data):
        raise IndexError
    value = first & 0x3F
    for b in data[pos + 1 : pos + size]:
        value = (value << 8) | b
    return value, pos + size


@dataclass(slots=True)
class LongHeader:
    version: int
    kind: int
    dcid: bytes
    scid: bytes
    header_len: int  # up to (not including) the packet number
    end: int  # end of this packet inside the datagram


def long_header(datagram: bytes, pos: int = 0) -> LongHeader | None:
    try:
        first = datagram[pos]
        if not first & 0x80:
            return None
        version = struct.unpack(">I", datagram[pos + 1 : pos + 5])[0]
        if version not in SALTS:
            return None
        p = pos + 5
        dcid = datagram[p + 1 : p + 1 + datagram[p]]
        p += 1 + len(dcid)
        scid = datagram[p + 1 : p + 1 + datagram[p]]
        p += 1 + len(scid)
        kind = (first >> 4) & 0x03
        if kind == RETRY_TYPE[version]:
            return LongHeader(version, kind, dcid, scid, p, len(datagram))
        if kind == INITIAL_TYPE[version]:
            token_len, p = _varint(datagram, p)
            p += token_len
        length, p = _varint(datagram, p)
        if p + length > len(datagram):
            return None
        return LongHeader(version, kind, dcid, scid, p, p + length)
    except (IndexError, struct.error):
        return None


def _header_mask(hp_key: bytes, sample: bytes) -> bytes:
    """RFC 9001 5.4.3: the mask is AES applied to one 16-byte block, the sample.

    The RFC writes it as AES-ECB(hp_key, sample). The first keystream block of
    AES-CTR started at counter `sample` is that very same AES(hp_key, sample),
    so we take it from CTR and never call ECB, which is unsafe for real data.
    """
    encryptor = Cipher(algorithms.AES(hp_key), modes.CTR(sample)).encryptor()
    return encryptor.update(bytes(16)) + encryptor.finalize()


def decrypt_initial(datagram: bytes, pos: int, h: LongHeader, keys: Keys) -> bytes | None:
    """Remove header protection and decrypt one Initial packet; None if it does not open."""
    sample_at = h.header_len + 4
    if sample_at + 16 > h.end:
        return None
    sample = datagram[sample_at : sample_at + 16]
    mask = _header_mask(keys.hp, sample)
    first = datagram[pos] ^ (mask[0] & 0x0F)
    pn_len = (first & 0x03) + 1
    pn_bytes = bytes(
        b ^ m
        for b, m in zip(datagram[h.header_len : h.header_len + pn_len], mask[1:], strict=False)
    )
    header = bytes([first]) + datagram[pos + 1 : h.header_len] + pn_bytes
    pn = int.from_bytes(pn_bytes, "big")
    nonce = (int.from_bytes(keys.iv, "big") ^ pn).to_bytes(12, "big")
    try:
        return AESGCM(keys.key).decrypt(nonce, datagram[h.header_len + pn_len : h.end], header)
    except (InvalidTag, ValueError):  # not ours, or damaged
        return None


def crypto_frames(plain: bytes) -> list[tuple[int, bytes]]:
    """CRYPTO frames (offset, data) from a decrypted Initial payload."""
    out = []
    pos = 0
    try:
        while pos < len(plain):
            kind, pos = _varint(plain, pos)
            if kind == 0x00 or kind == 0x01:  # PADDING, PING
                continue
            if kind == 0x06:  # CRYPTO
                offset, pos = _varint(plain, pos)
                length, pos = _varint(plain, pos)
                out.append((offset, plain[pos : pos + length]))
                pos += length
            elif kind in (0x02, 0x03):  # ACK
                _, pos = _varint(plain, pos)  # largest acknowledged
                _, pos = _varint(plain, pos)  # delay
                count, pos = _varint(plain, pos)
                _, pos = _varint(plain, pos)  # first range
                for _ in range(count):
                    _, pos = _varint(plain, pos)
                    _, pos = _varint(plain, pos)
                if kind == 0x03:
                    for _ in range(3):
                        _, pos = _varint(plain, pos)
            elif kind in (0x1C, 0x1D):  # CONNECTION_CLOSE
                _, pos = _varint(plain, pos)
                if kind == 0x1C:
                    _, pos = _varint(plain, pos)
                length, pos = _varint(plain, pos)
                pos += length
            else:
                break  # not allowed in Initial packets
    except IndexError:
        pass
    return out


@dataclass(slots=True)
class CryptoStream:
    """CRYPTO data for one direction, put back in order by offset."""

    pieces: dict[int, bytes] = field(default_factory=dict)

    def add(self, offset: int, data: bytes) -> None:
        if offset < 65536 and offset not in self.pieces:
            self.pieces[offset] = data

    def contiguous(self) -> bytes:
        out = bytearray()
        for offset in sorted(self.pieces):
            data = self.pieces[offset]
            if offset > len(out):
                break
            out += data[len(out) - offset :]
        return bytes(out)


@dataclass(slots=True)
class QuicFlow:
    version: int | None = None
    client_dcids: list[bytes] = field(default_factory=list)
    client: CryptoStream = field(default_factory=CryptoStream)
    server: CryptoStream = field(default_factory=CryptoStream)
    undecryptable: int = 0

    def feed(self, datagram: bytes, *, from_client: bool) -> None:
        pos = 0
        while pos < len(datagram):
            h = long_header(datagram, pos)
            if h is None:
                return  # short header or garbage: nothing more in the clear
            if self.version is None:
                self.version = h.version
            if h.kind == INITIAL_TYPE[h.version]:
                if from_client and h.dcid not in self.client_dcids:
                    self.client_dcids.append(h.dcid)
                candidates = [h.dcid] if from_client else list(reversed(self.client_dcids))
                for dcid in candidates:
                    plain = decrypt_initial(
                        datagram, pos, h, initial_keys(h.version, dcid, server=not from_client)
                    )
                    if plain is not None:
                        stream = self.client if from_client else self.server
                        for offset, data in crypto_frames(plain):
                            stream.add(offset, data)
                        break
                else:
                    self.undecryptable += 1
            if h.end <= pos:
                return
            pos = h.end


def is_quic_initial(datagram: bytes) -> bool:
    h = long_header(datagram)
    return h is not None and h.kind == INITIAL_TYPE[h.version] and len(datagram) >= 1200
