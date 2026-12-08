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
HRR, SERVER_HELLO, ALERT, NO_ANSWER, CLOSED, REFUSED, MALFORMED, NOT_TLS = (
    "hello_retry_request",
    "server_hello",
    "alert",
    "no_answer",
    "closed",
    "refused",
    "malformed",  # looked like TLS, but could not be read
    "not_tls",  # the server answered with something else (HTTP, a banner...)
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
    chain_complete: bool | None = None  # False: only the leaf could be read (Python < 3.13)
    errors: list[str] = field(default_factory=list)


def judge_key_exchange(r: ProbeResult, offered: tuple[int, ...]) -> None:
    """Fill state, reason and group from the answers to the full offer.

    A server behind a load balancer can answer differently each time: if any
    answer is classical, the connection can be classical, so it is reported
    as classical ("mixed") and every answer is kept. It is post-quantum only
    if every answer was seen and every one was post-quantum ("unstable" if
    some answers were missing). Our ClientHello carries no key, so a TLS 1.3
    server has to ask for one (HelloRetryRequest); a plain TLS 1.3
    ServerHello cannot be right and is "invalid".
    """
    verdicts = [_verdict(a, offered) for a in r.answers]
    judged = [v for v in verdicts if v is not None]
    if not judged:
        alerts = [a for a in r.answers if a.kind == ALERT and a.alert is not None]
        if alerts:
            r.state, r.reason, r.alert = UNKNOWN, "failed", alert_name(alerts[0].alert or 0)
        elif any(a.kind == NOT_TLS for a in r.answers):
            r.state, r.reason = UNKNOWN, "not_tls"
        elif any(a.kind == MALFORMED for a in r.answers):
            r.state, r.reason = UNKNOWN, "invalid"
        else:
            r.state, r.reason = UNKNOWN, "no_answer"
        return
    states = [v[0] for v in judged]
    if CLASSICAL in states:
        classical = next(v for v in judged if v[0] == CLASSICAL)
        state, reason, code = (CLASSICAL, "mixed", classical[2]) if PQ in states else classical
    elif UNKNOWN in states:
        state, reason, code = next(v for v in judged if v[0] == UNKNOWN)
    elif len(judged) < len(r.answers):  # all post-quantum, but some answers missing
        state, reason, code = UNKNOWN, "unstable", judged[0][2]
    else:
        state, reason, code = judged[0]
    r.state, r.reason = state, reason
    if code is not None:
        r.group_code, r.group = code, tls_group_name(code)


def _verdict(a: HelloAnswer, offered: tuple[int, ...]) -> tuple[str, str, int | None] | None:
    if a.kind not in (HRR, SERVER_HELLO):
        return None
    if a.version is not None and a.version < 0x0304:
        return (CLASSICAL, "old_protocol", a.group)
    if a.kind == SERVER_HELLO or a.group is None or a.group not in offered:
        return (UNKNOWN, "invalid", a.group)
    group = tls_group(a.group)
    if group is None:
        return (UNKNOWN, "unsupported", a.group)
    return (PQ, "ok", a.group) if is_pq(group.kind) else (CLASSICAL, "server", a.group)


def judge_pq_support(answer: HelloAnswer | None) -> bool | None:
    """Did the server accept a ClientHello offering only post-quantum groups?"""
    if answer is None:
        return None
    if answer.kind == HRR and answer.group is not None:  # with no key sent, only an HRR is right
        group = tls_group(answer.group)
        if group is not None and answer.version == 0x0304:
            return is_pq(group.kind)
        return None
    if answer.kind == ALERT:
        return False
    return None


def judge_certificates(chain: list[CertificateInfo], complete: bool = True) -> str:
    """The chain is as strong as its weakest signature; unknown beats nothing.

    If only the leaf could be read, a classical leaf still makes the chain
    classical, but a post-quantum leaf proves nothing about the rest.
    """
    if not chain:
        return UNKNOWN
    states = {c.state for c in chain}
    if CLASSICAL in states:
        return CLASSICAL
    if states == {PQ} and complete:
        return PQ
    return UNKNOWN


def kind_state(kind: Kind | None) -> str:
    if kind is None:
        return UNKNOWN
    return PQ if is_pq(kind) else CLASSICAL
