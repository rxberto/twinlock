"""The verdict for one connection: pq, classical or unknown, and why.

The rule that matters most: a connection is only `pq` or `classical` when the
server's answer has been seen. Anything less is `unknown`. These functions
only look at facts already read from a handshake (twinlock.core.handshake).
"""

from dataclasses import dataclass, field

from twinlock.core.handshake import ClientHello, KexInit, ServerFlight
from twinlock.core.registry import (
    TLS_VERSIONS,
    Kind,
    alert_name,
    is_pq,
    ssh_is_marker,
    ssh_kex_kind,
    tls_group,
    tls_group_name,
)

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
    reason: str  # see REASONS in report.py
    resumed: bool = False
    ech: bool = False
    draft: bool = False  # pq through a pre-standard Kyber code point
    alert: str | None = None  # TLS alert the server sent instead of finishing
    hello_size: int | None = None  # first ClientHello over TCP, in bytes
    hello_packets: int | None = None  # TCP segments that carried it
    hint: str | None = None  # pq_only, large_hello: a likely cause, not a verdict
    first_seen: float = 0.0


@dataclass(slots=True)
class Scan:
    capture: str
    results: list[Result] = field(default_factory=list)
    frames: int = 0
    truncated: bool = False
    other_flows: int = 0  # TCP/UDP flows that were not TLS, SSH or QUIC


def judge_tls(
    hellos: list[ClientHello], flight: ServerFlight, base: Result, *, quic_v: str | None
) -> Result:
    r = base
    client = hellos[0] if hellos else None
    if client is not None:
        r.sni, r.ech = client.sni, client.ech
    final = flight.final
    if final is None:
        r.state, r.reason = UNKNOWN, "no_answer"
        if flight.alert is not None:
            r.reason, r.alert = "failed", alert_name(flight.alert)
            kinds = [tls_group(g) for c in hellos for g in c.groups if not _grease(g)]
            if kinds and all(k is not None and is_pq(k.kind) for k in kinds):
                r.hint = "pq_only"
        return r
    r.version = quic_v or TLS_VERSIONS.get(final.version, f"0x{final.version:04x}")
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
    if client is not None and not _keyed(final.group, hellos):
        r.state, r.reason = UNKNOWN, "invalid"  # a client must reject this answer
    elif group is None:
        r.state, r.reason = UNKNOWN, "unsupported"
    elif is_pq(group.kind):
        r.state, r.reason, r.draft = PQ, "ok", group.kind is Kind.PQ_DRAFT
    elif client is None:
        r.state, r.reason = CLASSICAL, "partial"  # we cannot tell whose choice it was
    else:
        r.state, r.reason = CLASSICAL, "server" if offered_pq else "client"
    return r


def judge_ssh(client: KexInit | None, server: KexInit | None, r: Result) -> Result:
    if server is None:
        r.state, r.reason = UNKNOWN, "no_answer"
        return r
    r.version = f"SSH {server.version}"
    if client is None:
        r.state, r.reason = UNKNOWN, "partial"
        return r
    chosen = negotiate(client, server)
    if chosen is None:
        r.state, r.reason = UNKNOWN, "unsupported"
        return r
    r.group = chosen
    kind = ssh_kex_kind(chosen)
    # In SSH the client's order decides (RFC 4253, 7.1). The server is only to
    # blame when it has none of the post-quantum methods the client offered.
    server_had_pq = any(is_pq(ssh_kex_kind(n)) and n in server.kex for n in client.kex)
    if kind is None:
        r.state, r.reason = UNKNOWN, "unsupported"
    elif is_pq(kind):
        r.state, r.reason, r.draft = PQ, "ok", kind is Kind.PQ_DRAFT
    elif server_had_pq or not any(is_pq(ssh_kex_kind(n)) for n in client.kex):
        r.state, r.reason = CLASSICAL, "client"
    else:
        r.state, r.reason = CLASSICAL, "server"
    return r


def negotiate(client: KexInit, server: KexInit) -> str | None:
    """RFC 4253 7.1: the first client method the server also supports."""
    offered = set(server.kex)
    for name in client.kex:
        if not ssh_is_marker(name) and name in offered:
            return name
    return None


def _grease(code: int) -> bool:
    """RFC 8701 reserved values (0x0A0A, 0x1A1A, ...): noise, not an offer."""
    return code & 0x0F0F == 0x0A0A and code >> 8 == code & 0xFF


def _keyed(group: int, hellos: list[ClientHello]) -> bool:
    """RFC 8446, 4.2.8: the server's share must match one the client sent.

    After a HelloRetryRequest the last ClientHello carries the requested share.
    Without key_share data (a capture that lost it) supported_groups is checked.
    """
    last = hellos[-1]
    if last.key_shares:
        return group in last.key_shares
    return any(group in c.groups for c in hellos)
