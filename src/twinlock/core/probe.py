"""What an active probe learnt about one server, and the verdicts it allows.

Two separate axes, because today they usually differ: the key exchange
(is the session protected against "harvest now, decrypt later"?) and the
certificate chain (can the server prove who it is after a quantum computer
exists?). A classical certificate with a post-quantum key exchange is the
normal case today.
"""

from dataclasses import dataclass, field

from twinlock.core.registry import (
    TLS_VERSIONS,
    Kind,
    alert_name,
    is_pq,
    tls_group,
    tls_group_name,
)
from twinlock.core.verdict import CLASSICAL, PQ, UNKNOWN

# What came back after one ClientHello.
HRR, SERVER_HELLO, ALERT, NO_ANSWER, CLOSED, REFUSED, MALFORMED = (
    "hello_retry_request",
    "server_hello",
    "alert",
    "no_answer",
    "closed",
    "refused",
    "malformed",
)


@dataclass(frozen=True, slots=True)
class HelloAnswer:
    """The server's reply to one ClientHello that offered groups but no key."""

    kind: str
    version: int | None = None  # TLS version chosen (ServerHello)
    group: int | None = None  # group the server asked for (HRR) or used (TLS 1.2 curve)
    alert: int | None = None

    def describe(self) -> str:
        if self.kind in (HRR, SERVER_HELLO):
            version = TLS_VERSIONS.get(self.version or 0, "?")
            group = tls_group_name(self.group) if self.group is not None else "no group"
            return f"{version} {group}"
        if self.kind == ALERT and self.alert is not None:
            return f"alert {alert_name(self.alert)}"
        return self.kind.replace("_", " ")


@dataclass(frozen=True, slots=True)
class CertificateInfo:
    """One certificate of the chain. Names come from the server: untrusted text."""

    subject: str
    issuer: str
    signature_algorithm: str
    key_algorithm: str
    key_size: int | None
    not_after: str  # ISO 8601, UTC
    expired: bool
    state: str  # pq, classical or unknown: the signature algorithm's


@dataclass(slots=True)
class ProbeResult:
    host: str
    port: int
    sni: str | None
    address: str | None = None
    tls13: bool | None = None
    tls12: bool | None = None
    answers: list[HelloAnswer] = field(default_factory=list)  # one per repetition
    pq_only: HelloAnswer | None = None
    certificates: list[CertificateInfo] = field(default_factory=list)
    state: str = UNKNOWN
    reason: str = "no_answer"
    group: str | None = None
    group_code: int | None = None
    alert: str | None = None
    pq_supported: bool | None = None
    certificate_state: str = UNKNOWN
    errors: list[str] = field(default_factory=list)


def judge_key_exchange(r: ProbeResult, offered: tuple[int, ...]) -> None:
    """Fill state, reason and group from the answers to the full offer.

    A server behind a load balancer can answer differently each time: if any
    answer is classical, the connection can be classical, so it is reported
    as classical ("mixed") and every answer is kept.
    """
    useful = [a for a in r.answers if a.kind in (HRR, SERVER_HELLO)]
    if not useful:
        alerts = [a for a in r.answers if a.kind == ALERT and a.alert is not None]
        if alerts:
            r.state, r.reason, r.alert = UNKNOWN, "failed", alert_name(alerts[0].alert or 0)
        else:
            r.state, r.reason = UNKNOWN, "no_answer"
        return
    verdicts = []
    for a in useful:
        if a.version is not None and a.version < 0x0304:
            verdicts.append((CLASSICAL, "old_protocol", a.group))
        elif a.group is None or a.group not in offered:
            verdicts.append((UNKNOWN, "invalid", a.group))
        else:
            group = tls_group(a.group)
            if group is None:
                verdicts.append((UNKNOWN, "unsupported", a.group))
            elif is_pq(group.kind):
                verdicts.append((PQ, "ok", a.group))
            else:
                verdicts.append((CLASSICAL, "server", a.group))
    states = {v[0] for v in verdicts}
    first = verdicts[0]
    if UNKNOWN in states:
        state, reason, code = next(v for v in verdicts if v[0] == UNKNOWN)
    elif states == {PQ}:
        state, reason, code = first
    elif PQ in states:  # some answers post-quantum, some not
        state, reason, code = next((CLASSICAL, "mixed", v[2]) for v in verdicts if v[0] != PQ)
    else:
        state, reason, code = first
    r.state, r.reason = state, reason
    if code is not None:
        r.group_code, r.group = code, tls_group_name(code)


def judge_pq_support(answer: HelloAnswer | None) -> bool | None:
    """Did the server accept a ClientHello offering only post-quantum groups?"""
    if answer is None:
        return None
    if answer.kind in (HRR, SERVER_HELLO) and answer.group is not None:
        group = tls_group(answer.group)
        if group is not None and answer.version == 0x0304:
            return is_pq(group.kind)
        return None
    if answer.kind == ALERT:
        return False
    return None


def judge_certificates(chain: list[CertificateInfo]) -> str:
    """The chain is as strong as its weakest signature; unknown beats nothing."""
    if not chain:
        return UNKNOWN
    states = {c.state for c in chain}
    if CLASSICAL in states:
        return CLASSICAL
    if states == {PQ}:
        return PQ
    return UNKNOWN


def kind_state(kind: Kind | None) -> str:
    if kind is None:
        return UNKNOWN
    return PQ if is_pq(kind) else CLASSICAL
