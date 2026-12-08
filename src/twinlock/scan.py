"""Turn a capture into one verdict per connection.

The pipeline: read the file and decode packets (twinlock.adapters.capture),
put TCP streams back together, read the handshakes
(twinlock.adapters.protocols) and let twinlock.core.verdict judge them.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from twinlock.adapters.capture.files import Capture
from twinlock.adapters.capture.packets import Packet, decode
from twinlock.adapters.capture.tcp import Connection, Reassembler
from twinlock.adapters.protocols import quic, ssh, tls
from twinlock.core.handshake import ServerFlight
from twinlock.core.verdict import UNKNOWN, Result, Scan, judge_ssh, judge_tls

# ---------------------------------------------------------------------------
# Deciding who is the client in a TCP connection


def _roles(conn: Connection) -> tuple[tuple[str, int], tuple[str, int]]:
    """Client and server: from the SYN or SYN-ACK, else from what each side sent."""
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
    client, server = _roles(conn)
    c_dir = conn.direction(client)
    c_stream, _ = c_dir.stream()
    s_stream, _ = conn.direction(server).stream()
    # Without the TCP handshake, who is the client is a reading of the content
    # (or a guess from the ports). That is only enough for a verdict when both
    # sides were heard and the protocol itself says which is which (TLS).
    seen_start = conn.client is not None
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
        hellos = tls.client_hellos(c_stream)
        if not c_stream:
            base.reason = "partial"  # the client said nothing: its offer cannot be checked
            return base
        result = judge_tls(hellos, tls.server_flight(s_stream), base, quic_v=None)
        end = tls.first_hello_end(c_stream) if hellos else None
        if end is not None:
            result.hello_size = hellos[0].size
            result.hello_packets = c_dir.segments_before(end)
            # The hint needs the capture to show the offer was lost: the server
            # sent nothing and never acknowledged the end of the ClientHello,
            # and the client gave up on it (sent it again, or closed).
            s_dir = conn.direction(server)
            if (
                result.reason == "no_answer"
                and result.hello_packets > 1
                and seen_start
                and c_dir.isn is not None
                and not s_stream
                and s_dir.acked < end
                and c_dir.gave_up()
            ):
                result.hint = "large_hello"
        return result
    if ssh.looks_like_ssh(c_stream) or ssh.looks_like_ssh(s_stream):
        base.protocol = "ssh"
        if not seen_start:
            base.reason = "partial"  # both sides send the same messages: no way to tell
            return base
        return judge_ssh(ssh.parse(c_stream), ssh.parse(s_stream), base)
    return None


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
    flight = ServerFlight()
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
    return judge_tls(hellos, flight, base, quic_v=version)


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
