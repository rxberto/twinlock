"""Turn a capture into one verdict per connection.

The rule that matters most: a connection is only `pq` or `classical` when the
server's answer has been seen. Anything less is `unknown`.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from twinlock.sensor import quic, ssh, tls
from twinlock.sensor.capture import Capture
from twinlock.sensor.packets import Packet, decode
from twinlock.sensor.registry import Kind, is_pq, ssh_kex_kind, tls_group, tls_group_name
from twinlock.sensor.tcp import Connection, Reassembler

PQ, CLASSICAL, UNKNOWN = "pq", "classical", "unknown"


@dataclass(slots=True)
class Result:
    """What Twinlock reports for one connection."""

    client: str
    server: str
    port: int
    sni: str | None
    protocol: str  # tls, ssh, quic
    version: str | None
    group: str | None
    group_code: int | None
    state: str  # pq, classical, unknown
    reason: str  # ok, server, client, old_protocol, partial, no_answer, resumed, unsupported
    resumed: bool = False
    ech: bool = False
    draft: bool = False  # pq through a pre-standard Kyber code point
    first_seen: float = 0.0


@dataclass(slots=True)
class Scan:
    capture: str
    results: list[Result] = field(default_factory=list)
    frames: int = 0
    truncated: bool = False
    other_flows: int = 0  # TCP/UDP flows that were not TLS, SSH or QUIC


# ---------------------------------------------------------------------------
# TLS (over TCP, and inside QUIC)


def _judge_tls(
    hellos: list[tls.ClientHello], flight: tls.ServerFlight, base: Result, *, quic_v: str | None
) -> Result:
    r = base
    client = hellos[0] if hellos else None
    if client is not None:
        r.sni, r.ech = client.sni, client.ech
    final = flight.final
    if final is None:
        r.state, r.reason = UNKNOWN, "no_answer"
        return r
    r.version = quic_v or tls.VERSIONS.get(final.version, f"0x{final.version:04x}")
    offered_pq = client is not None and any(
        is_pq(g.kind) for c in hellos for g in map(tls_group, c.groups) if g
    )
    if final.version < 0x0304:
        r.state, r.reason = CLASSICAL, "old_protocol"
        if flight.curve is not None:
            r.group_code, r.group = flight.curve, tls_group_name(flight.curve)
        if flight.change_cipher_spec_before_certificate or (
            client is not None and client.session_id and client.session_id == final.session_id
        ):
            r.resumed = True
        return r
    r.resumed = final.psk
    if final.group is None:  # TLS 1.3 resumption without a fresh key exchange (psk_ke)
        r.state, r.reason = UNKNOWN, "resumed"
        return r
    r.group_code, r.group = final.group, tls_group_name(final.group)
    group = tls_group(final.group)
    if group is None:
        r.state, r.reason = UNKNOWN, "unsupported"
    elif is_pq(group.kind):
        r.state, r.reason, r.draft = PQ, "ok", group.kind is Kind.PQ_DRAFT
    elif client is None:
        r.state, r.reason = CLASSICAL, "partial"  # we cannot tell whose choice it was
    else:
        r.state, r.reason = CLASSICAL, "server" if offered_pq else "client"
    return r


# ---------------------------------------------------------------------------
# Deciding who is the client in a TCP connection


def _roles(conn: Connection) -> tuple[tuple[str, int], tuple[str, int]] | None:
    sides = [conn.a, conn.b]
    streams = {s: conn.direction(s).stream()[0] for s in sides}
    if conn.client is not None:
        return conn.client, conn.other(conn.client)
    for s in sides:  # content decides when the SYN was not captured
        data = streams[s]
        if tls.looks_like_tls(data) and len(data) > 5:
            msgs = tls.handshake_messages(b"".join(d for _, d in tls.records(data)[0]))
            if msgs and msgs[0][0] == tls.CLIENT_HELLO:
                return s, conn.other(s)
            if msgs and msgs[0][0] == tls.SERVER_HELLO:
                return conn.other(s), s
    a, b = sides
    return (a, b) if a[1] > b[1] else (b, a)  # the lower port is usually the server


def _analyse_tcp(conn: Connection) -> Result | None:
    roles = _roles(conn)
    if roles is None:
        return None
    client, server = roles
    c_stream, _ = conn.direction(client).stream()
    s_stream, _ = conn.direction(server).stream()
    base = Result(
        client=client[0],
        server=server[0],
        port=server[1],
        sni=None,
        protocol="tls",
        version=None,
        group=None,
        group_code=None,
        state=UNKNOWN,
        reason="no_answer",
        first_seen=conn.first_seen,
    )
    if tls.looks_like_tls(c_stream) or tls.looks_like_tls(s_stream):
        return _judge_tls(
            tls.client_hellos(c_stream), tls.server_flight(s_stream), base, quic_v=None
        )
    if ssh.looks_like_ssh(c_stream) or ssh.looks_like_ssh(s_stream):
        base.protocol = "ssh"
        return _judge_ssh(ssh.parse(c_stream), ssh.parse(s_stream), base)
    return None


def _judge_ssh(client: ssh.KexInit | None, server: ssh.KexInit | None, r: Result) -> Result:
    if server is None:
        r.state, r.reason = UNKNOWN, "no_answer"
        return r
    r.version = f"SSH {server.version}"
    if client is None:
        r.state, r.reason = UNKNOWN, "partial"
        return r
    chosen = ssh.negotiate(client, server)
    if chosen is None:
        r.state, r.reason = UNKNOWN, "unsupported"
        return r
    r.group = chosen
    kind = ssh_kex_kind(chosen)
    offered_pq = any(is_pq(ssh_kex_kind(n)) for n in client.kex)
    if kind is None:
        r.state, r.reason = UNKNOWN, "unsupported"
    elif is_pq(kind):
        r.state, r.reason, r.draft = PQ, "ok", kind is Kind.PQ_DRAFT
    else:
        r.state, r.reason = CLASSICAL, "server" if offered_pq else "client"
    return r


# ---------------------------------------------------------------------------
# QUIC


@dataclass(slots=True)
class _Udp:
    client: tuple[str, int]
    server: tuple[str, int]
    first_seen: float
    flow: quic.QuicFlow = field(default_factory=quic.QuicFlow)


def _analyse_quic(u: _Udp) -> Result:
    base = Result(
        client=u.client[0],
        server=u.server[0],
        port=u.server[1],
        sni=None,
        protocol="quic",
        version=None,
        group=None,
        group_code=None,
        state=UNKNOWN,
        reason="no_answer",
        first_seen=u.first_seen,
    )
    hellos = []
    for kind, body in tls.handshake_messages(u.flow.client.contiguous()):
        if kind != tls.CLIENT_HELLO:
            break
        try:
            hellos.append(tls.parse_client_hello(body))
        except tls.MalformedError:
            break
    flight = tls.ServerFlight()
    for kind, body in tls.handshake_messages(u.flow.server.contiguous()):
        if kind == tls.SERVER_HELLO:
            try:
                flight.hellos.append(tls.parse_server_hello(body))
            except tls.MalformedError:
                break
    if not hellos and not flight.hellos and u.flow.undecryptable:
        base.state, base.reason = UNKNOWN, "unsupported"
        return base
    version = quic.NAMES.get(u.flow.version or 0)
    return _judge_tls(hellos, flight, base, quic_v=version)


# ---------------------------------------------------------------------------


def _udp_key(p: Packet) -> tuple[tuple[str, int], tuple[str, int]]:
    x, y = (p.src, p.sport), (p.dst, p.dport)
    return (x, y) if x <= y else (y, x)


def scan(path: Path) -> Scan:
    capture = Capture(path)
    out = Scan(capture=path.name)
    reassembler = Reassembler()
    udp: dict[tuple[tuple[str, int], tuple[str, int]], _Udp] = {}
    other_udp: set[tuple[tuple[str, int], tuple[str, int]]] = set()

    def finished(conns: Iterator[Connection]) -> None:
        for conn in conns:
            has_data = any(d.segments for d in conn.dirs.values())
            result = _analyse_tcp(conn) if has_data else None
            if result is not None:
                out.results.append(result)
            elif has_data:
                out.other_flows += 1

    for frame in capture:
        p = decode(frame.linktype, frame.data, frame.timestamp)
        if p is None:
            continue
        if p.protocol == 6:
            finished(reassembler.feed(p))
        elif p.payload:
            key = _udp_key(p)
            u = udp.get(key)
            if u is None:
                if key in other_udp:
                    continue
                if not quic.is_quic_initial(p.payload):
                    other_udp.add(key)
                    continue
                u = udp[key] = _Udp((p.src, p.sport), (p.dst, p.dport), p.timestamp)
            u.flow.feed(p.payload, from_client=(p.src, p.sport) == u.client)
    finished(reassembler.finish())
    out.results.extend(_analyse_quic(u) for u in udp.values())
    out.other_flows += len(other_udp)
    out.results.sort(key=lambda r: r.first_seen)
    out.frames, out.truncated = capture.frames_read, capture.truncated
    return out
