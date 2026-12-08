"""The only code in Twinlock that opens network connections.

Every function here gets an address that came from the user's targets file
(src/twinlock/core/targets.py) and is called through the rate limiter. Only
handshake metadata is kept: no application data is sent or read.
"""

import socket
import ssl
import time

from twinlock.adapters.protocols import tls
from twinlock.core.probe import (
    ALERT,
    CLOSED,
    HRR,
    MALFORMED,
    NO_ANSWER,
    NOT_TLS,
    REFUSED,
    SERVER_HELLO,
    HelloAnswer,
)

READ_LIMIT = 64 * 1024
TLS12_EXTRA = 1.0  # seconds to wait for a TLS 1.2 ServerKeyExchange after its ServerHello


def resolve(host: str, port: int) -> str:
    """The first address of a listed name (or the address itself)."""
    info = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return str(info[0][4][0])


def send_hello(address: str, port: int, record: bytes, timeout: float) -> HelloAnswer:
    """Send one ClientHello and read until the server's first answer is clear."""
    try:
        sock = socket.create_connection((address, port), timeout=timeout)
    except ConnectionRefusedError:
        return HelloAnswer(REFUSED)
    except OSError:
        return HelloAnswer(NO_ANSWER)
    with sock:
        try:
            sock.sendall(record)
            return _read_answer(sock, timeout)
        except OSError:
            return HelloAnswer(NO_ANSWER)


def _read_answer(sock: socket.socket, timeout: float) -> HelloAnswer:
    data = bytearray()
    deadline = time.monotonic() + timeout
    extra_until: float | None = None
    while len(data) < READ_LIMIT:
        now = time.monotonic()
        limit = deadline if extra_until is None else min(deadline, extra_until)
        if now >= limit:
            break
        sock.settimeout(limit - now)
        try:
            chunk = sock.recv(4096)
        except TimeoutError:
            break
        if not chunk:
            break
        data += chunk
        answer = _answer(bytes(data))
        if answer is not None:
            if answer.kind == SERVER_HELLO and answer.version != 0x0304 and answer.group is None:
                extra_until = extra_until or time.monotonic() + TLS12_EXTRA  # wait for the curve
                continue
            return answer
    if not data:
        return HelloAnswer(NO_ANSWER if extra_until is None else CLOSED)
    seen = bytes(data)
    return _answer(seen) or HelloAnswer(MALFORMED if _is_tls(seen) else CLOSED)


def _is_tls(data: bytes) -> bool:
    """A TLS record header: handshake or alert, version 3.x."""
    return len(data) >= 5 and data[0] in (tls.HANDSHAKE, tls.ALERT) and data[1] == 3


def _answer(data: bytes) -> HelloAnswer | None:
    if len(data) < 5:
        return None
    if not _is_tls(data):
        return HelloAnswer(NOT_TLS)
    flight = tls.server_flight(data)
    if flight.alert is not None and not flight.hellos:
        return HelloAnswer(ALERT, alert=flight.alert)
    if not flight.hellos:
        return None
    hello = flight.hellos[0]
    if hello.retry:
        return HelloAnswer(HRR, version=hello.version, group=hello.group)
    group = hello.group if hello.version >= 0x0304 else flight.curve
    return HelloAnswer(SERVER_HELLO, version=hello.version, group=group)


def _context(maximum: ssl.TLSVersion | None = None) -> ssl.SSLContext:
    # Inventory, not trust: the chain is read and described, not verified.
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE  # we describe certificates here, we do not trust them
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    if maximum is not None:
        ctx.minimum_version = ctx.maximum_version = maximum
    return ctx


def handshake_works(address: str, port: int, sni: str | None, version: ssl.TLSVersion,
                    timeout: float) -> bool | None:  # fmt: skip
    """Can a handshake at exactly this TLS version finish? None if nobody answered."""
    try:
        with (
            socket.create_connection((address, port), timeout=timeout) as raw,
            _context(version).wrap_socket(raw, server_hostname=sni),
        ):
            return True
    except ssl.SSLError:
        return False
    except OSError:
        return None


def certificate_chain(
    address: str, port: int, sni: str | None, timeout: float
) -> tuple[list[bytes], bool]:
    """The certificates the server sent, leaf first, as DER, and whether that is
    the whole chain (Python 3.13+) or only the leaf. Raises OSError."""
    with (
        socket.create_connection((address, port), timeout=timeout) as raw,
        _context().wrap_socket(raw, server_hostname=sni) as conn,
    ):
        chain = conn.get_unverified_chain() if hasattr(conn, "get_unverified_chain") else None
        if chain:  # Python 3.13+
            return [bytes(c) for c in chain], True
        leaf = conn.getpeercert(binary_form=True)
        return ([leaf] if leaf else []), False
