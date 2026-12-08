"""Read the parts of a TLS handshake that say which key exchange was agreed.

Only the messages sent in the clear are read: ClientHello, ServerHello (or
HelloRetryRequest) and, in TLS 1.2, ServerKeyExchange. RFC 8446 (TLS 1.3),
RFC 5246 (TLS 1.2), RFC 8422 (ECDHE curves), draft-ietf-tls-esni (ECH).
"""

import struct
from dataclasses import dataclass, field

HANDSHAKE, CHANGE_CIPHER_SPEC, ALERT, APPLICATION_DATA = 22, 20, 21, 23
CLIENT_HELLO, SERVER_HELLO, CERTIFICATE, SERVER_KEY_EXCHANGE = 1, 2, 11, 12
EXT_SERVER_NAME, EXT_SUPPORTED_GROUPS, EXT_SUPPORTED_VERSIONS = 0, 10, 43
EXT_KEY_SHARE, EXT_PRE_SHARED_KEY, EXT_ECH = 51, 41, 0xFE0D
# RFC 8446, 4.1.3: a HelloRetryRequest is a ServerHello with this random.
HRR_RANDOM = bytes.fromhex("cf21ad74e59a6111be1d8c021e65b891c2a211167abb8c5e079e09e2c8a8339c")
VERSIONS = {0x0304: "TLS 1.3", 0x0303: "TLS 1.2", 0x0302: "TLS 1.1", 0x0301: "TLS 1.0"}
VERSIONS[0x0300] = "SSL 3.0"


class MalformedError(Exception):
    pass


@dataclass(slots=True)
class ClientHello:
    sni: str | None = None
    groups: list[int] = field(default_factory=list)  # supported_groups, in order
    key_shares: list[int] = field(default_factory=list)
    versions: list[int] = field(default_factory=list)
    session_id: bytes = b""
    ech: bool = False  # an outer ClientHello: the visible name is a cover


@dataclass(slots=True)
class ServerHello:
    version: int = 0
    cipher_suite: int = 0
    session_id: bytes = b""
    group: int | None = None  # key_share chosen by the server (TLS 1.3)
    psk: bool = False  # pre_shared_key accepted: resumption (TLS 1.3)
    retry: bool = False  # this is a HelloRetryRequest


@dataclass(slots=True)
class ServerFlight:
    hellos: list[ServerHello] = field(default_factory=list)
    curve: int | None = None  # TLS 1.2 ServerKeyExchange named curve
    certificate: bool = False
    change_cipher_spec_before_certificate: bool = False

    @property
    def final(self) -> ServerHello | None:
        """The ServerHello that settles the handshake (not a HelloRetryRequest)."""
        for h in self.hellos:
            if not h.retry:
                return h
        return None


class _Reader:
    def __init__(self, data: bytes) -> None:
        self.data, self.pos = data, 0

    def take(self, n: int) -> bytes:
        if n < 0 or self.pos + n > len(self.data):
            raise MalformedError("short")
        out = self.data[self.pos : self.pos + n]
        self.pos += n
        return out

    def u8(self) -> int:
        return self.take(1)[0]

    def u16(self) -> int:
        value: int = struct.unpack(">H", self.take(2))[0]
        return value

    def u24(self) -> int:
        b = self.take(3)
        return (b[0] << 16) | (b[1] << 8) | b[2]

    def vec(self, size: int) -> bytes:
        n = {1: self.u8, 2: self.u16, 3: self.u24}[size]()
        return self.take(n)

    @property
    def left(self) -> int:
        return len(self.data) - self.pos


def looks_like_tls(stream: bytes) -> bool:
    """A TLS record carrying a handshake: type 22, version 3.x."""
    return len(stream) >= 6 and stream[0] == HANDSHAKE and stream[1] == 3 and stream[2] <= 4


def records(stream: bytes) -> tuple[list[tuple[int, bytes]], bool]:
    """Split a stream into TLS records. The flag says whether it ended mid-record."""
    out: list[tuple[int, bytes]] = []
    r = _Reader(stream)
    while r.left >= 5:
        kind = r.u8()
        r.take(2)
        length = r.u16()
        if length > 18432 or r.left < length:
            return out, True
        out.append((kind, r.take(length)))
    return out, r.left > 0


def handshake_messages(data: bytes) -> list[tuple[int, bytes]]:
    """Split concatenated handshake bytes into (type, body), stopping at a partial one."""
    out: list[tuple[int, bytes]] = []
    r = _Reader(data)
    while r.left >= 4:
        kind = r.u8()
        length = r.u24()
        if r.left < length:
            break
        out.append((kind, r.take(length)))
    return out


def _extensions(r: _Reader) -> list[tuple[int, bytes]]:
    if r.left == 0:
        return []
    ext = _Reader(r.vec(2))
    out = []
    while ext.left:
        kind = ext.u16()
        out.append((kind, ext.vec(2)))
    return out


def parse_client_hello(body: bytes) -> ClientHello:
    r = _Reader(body)
    r.take(2 + 32)  # legacy_version, random
    hello = ClientHello(session_id=r.vec(1))
    r.vec(2)  # cipher_suites
    r.vec(1)  # compression_methods
    for kind, data in _extensions(r):
        e = _Reader(data)
        if kind == EXT_SERVER_NAME:
            names = _Reader(e.vec(2))
            while names.left:
                name_type, name = names.u8(), names.vec(2)
                if name_type == 0:
                    hello.sni = name.decode("utf-8", "backslashreplace")
        elif kind == EXT_SUPPORTED_GROUPS:
            g = _Reader(e.vec(2))
            hello.groups = [g.u16() for _ in range(g.left // 2)]
        elif kind == EXT_KEY_SHARE:
            shares = _Reader(e.vec(2))
            while shares.left:
                hello.key_shares.append(shares.u16())
                shares.vec(2)
        elif kind == EXT_SUPPORTED_VERSIONS:
            v = _Reader(e.vec(1))
            hello.versions = [v.u16() for _ in range(v.left // 2)]
        elif kind == EXT_ECH:
            hello.ech = len(data) > 0 and data[0] == 0  # 0 = outer, 1 = inner
    return hello


def parse_server_hello(body: bytes) -> ServerHello:
    r = _Reader(body)
    legacy = r.u16()
    random = r.take(32)
    hello = ServerHello(version=legacy, session_id=r.vec(1), retry=random == HRR_RANDOM)
    hello.cipher_suite = r.u16()
    r.u8()  # compression
    for kind, data in _extensions(r):
        e = _Reader(data)
        if kind == EXT_SUPPORTED_VERSIONS:
            hello.version = e.u16()
        elif kind == EXT_KEY_SHARE:
            hello.group = e.u16()  # ServerHello: group + key; HelloRetryRequest: group only
        elif kind == EXT_PRE_SHARED_KEY:
            hello.psk = True
    return hello


def parse_server_key_exchange_curve(body: bytes) -> int | None:
    """Named curve of an ECDHE ServerKeyExchange (RFC 8422, 5.4), else None."""
    if len(body) >= 3 and body[0] == 3:  # curve_type named_curve
        curve: int = struct.unpack(">H", body[1:3])[0]
        return curve
    return None


def client_hellos(stream: bytes) -> list[ClientHello]:
    """Every ClientHello in a client's stream (two after a HelloRetryRequest)."""
    recs, _ = records(stream)
    buffer = b"".join(data for kind, data in _clear_handshake(recs))
    out = []
    for kind, body in handshake_messages(buffer):
        if kind != CLIENT_HELLO:
            break
        try:
            out.append(parse_client_hello(body))
        except MalformedError:
            break
    return out


def _clear_handshake(recs: list[tuple[int, bytes]]) -> list[tuple[int, bytes]]:
    """Handshake records up to the point where encryption starts."""
    out = []
    for kind, data in recs:
        if kind == HANDSHAKE:
            out.append((kind, data))
        elif kind in (CHANGE_CIPHER_SPEC, ALERT):
            continue  # TLS 1.3 sends a dummy ChangeCipherSpec; alerts may be in the clear
        else:
            break
    return out


def server_flight(stream: bytes) -> ServerFlight:
    recs, _ = records(stream)
    flight = ServerFlight()
    buffer = bytearray()
    for kind, data in recs:
        if kind == CHANGE_CIPHER_SPEC:
            last = flight.hellos[-1] if flight.hellos else None
            if last is not None and (last.retry or last.version >= 0x0304):
                continue  # TLS 1.3 middlebox-compatibility dummy
            if last is not None and not flight.certificate:
                flight.change_cipher_spec_before_certificate = True  # TLS 1.2 resumption
            break
        if kind != HANDSHAKE:
            break
        buffer += data
        tls13 = False
        consumed = 0
        for msg_kind, body in handshake_messages(bytes(buffer)):
            consumed += 4 + len(body)
            try:
                if msg_kind == SERVER_HELLO:
                    hello = parse_server_hello(body)
                    flight.hellos.append(hello)
                    tls13 = hello.version >= 0x0304 and not hello.retry
                elif msg_kind == CERTIFICATE:
                    flight.certificate = True
                elif msg_kind == SERVER_KEY_EXCHANGE:
                    flight.curve = parse_server_key_exchange_curve(body)
            except MalformedError:
                return flight
            if tls13:
                return flight  # everything after the ServerHello is encrypted
        del buffer[:consumed]
    return flight
