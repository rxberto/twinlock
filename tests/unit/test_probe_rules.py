"""Rules of the active probe that need no network: verdicts and the brake."""

import pytest

from twinlock.adapters.probe.limiter import RateLimiter
from twinlock.core.probe import (
    ALERT,
    HRR,
    MALFORMED,
    NO_ANSWER,
    NOT_TLS,
    SERVER_HELLO,
    CertificateInfo,
    HelloAnswer,
    ProbeResult,
    judge_certificates,
    judge_key_exchange,
    judge_pq_support,
)
from twinlock.core.registry import signature_algorithm

OFFER = (0x11EC, 0x001D)
TLS13 = 0x0304


def judged(*answers: HelloAnswer) -> ProbeResult:
    r = ProbeResult("a.example", 443, "a.example", answers=list(answers))
    judge_key_exchange(r, OFFER)
    return r


def test_a_balancer_that_answers_both_ways_is_classical_and_keeps_every_answer() -> None:
    r = judged(HelloAnswer(HRR, TLS13, 0x11EC), HelloAnswer(HRR, TLS13, 0x001D))
    assert (r.state, r.reason, r.group) == ("classical", "mixed", "x25519")
    assert len(r.answers) == 2


def test_always_pq_is_pq() -> None:
    r = judged(HelloAnswer(HRR, TLS13, 0x11EC), HelloAnswer(HRR, TLS13, 0x11EC))
    assert (r.state, r.reason, r.group) == ("pq", "ok", "X25519MLKEM768")


def test_a_group_we_did_not_offer_is_unknown() -> None:
    assert judged(HelloAnswer(HRR, TLS13, 0x11EB)).state == "unknown"


def test_alert_only_is_a_failed_handshake() -> None:
    r = judged(HelloAnswer(ALERT, alert=40))
    assert (r.state, r.reason, r.alert) == ("unknown", "failed", "handshake_failure")


def test_silence_is_unknown() -> None:
    assert judged(HelloAnswer(NO_ANSWER)).reason == "no_answer"


def test_a_tls13_server_hello_to_a_hello_without_keys_is_invalid() -> None:
    """We sent no key: a correct TLS 1.3 server must ask for one (HRR)."""
    r = judged(HelloAnswer(SERVER_HELLO, TLS13, 0x11EC))
    assert (r.state, r.reason) == ("unknown", "invalid")
    assert judge_pq_support(HelloAnswer(SERVER_HELLO, TLS13, 0x11EC)) is None


@pytest.mark.parametrize("missing", [NO_ANSWER, MALFORMED, NOT_TLS, ALERT])
def test_pq_with_a_missing_answer_is_not_pq(missing: str) -> None:
    r = judged(HelloAnswer(HRR, TLS13, 0x11EC), HelloAnswer(missing, alert=40))
    assert (r.state, r.reason) == ("unknown", "unstable")


def test_classical_beats_a_missing_answer() -> None:
    r = judged(HelloAnswer(HRR, TLS13, 0x001D), HelloAnswer(NO_ANSWER))
    assert (r.state, r.reason) == ("classical", "server")


def test_classical_beats_an_answer_that_makes_no_sense() -> None:
    r = judged(HelloAnswer(HRR, TLS13, 0x11EC), HelloAnswer(HRR, TLS13, 0x001D),
               HelloAnswer(HRR, TLS13, 0x11EB))  # fmt: skip
    assert (r.state, r.reason) == ("classical", "mixed")


def test_an_answer_that_is_not_tls_is_said() -> None:
    assert judged(HelloAnswer(NOT_TLS), HelloAnswer(NOT_TLS)).reason == "not_tls"
    assert judged(HelloAnswer(MALFORMED)).reason == "invalid"


def test_tls12_is_old_protocol() -> None:
    r = judged(HelloAnswer(SERVER_HELLO, 0x0303, 0x001D))
    assert (r.state, r.reason) == ("classical", "old_protocol")


def test_pq_support() -> None:
    assert judge_pq_support(HelloAnswer(HRR, TLS13, 0x11EC)) is True
    assert judge_pq_support(HelloAnswer(ALERT, alert=40)) is False
    assert judge_pq_support(HelloAnswer(NO_ANSWER)) is None
    assert judge_pq_support(None) is None


def _cert(state: str) -> CertificateInfo:
    return CertificateInfo("CN=a", "CN=b", "x", "y", None, "2030-01-01T00:00:00Z", False, state)


def test_the_chain_is_as_strong_as_its_weakest_signature() -> None:
    assert judge_certificates([]) == "unknown"
    assert judge_certificates([_cert("pq"), _cert("pq")]) == "pq"
    assert judge_certificates([_cert("pq"), _cert("classical")]) == "classical"
    assert judge_certificates([_cert("pq"), _cert("unknown")]) == "unknown"
    # Only the leaf was read: a classical leaf is enough, a pq leaf is not.
    assert judge_certificates([_cert("classical")], complete=False) == "classical"
    assert judge_certificates([_cert("pq")], complete=False) == "unknown"


@pytest.mark.parametrize(
    ("oid", "name", "pq"),
    [
        ("2.16.840.1.101.3.4.3.18", "ML-DSA-65", True),  # FIPS 204, NIST CSOR
        ("2.16.840.1.101.3.4.3.20", "SLH-DSA-SHA2-128s", True),  # FIPS 205
        ("2.16.840.1.101.3.4.3.31", "SLH-DSA-SHAKE-256f", True),
        ("1.2.840.10045.4.3.2", "ecdsa-with-SHA256", False),
    ],
)
def test_signature_oids(oid: str, name: str, pq: bool) -> None:
    got_name, kind = signature_algorithm(oid)
    assert got_name == name
    assert kind is not None
    assert (kind.value == "pq") == pq


def test_an_unknown_signature_oid_stays_unknown() -> None:
    assert signature_algorithm("1.2.3.4") == ("1.2.3.4", None)


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0
        self.slept: list[float] = []

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def test_at_most_one_connection_per_second_and_host() -> None:
    clock = FakeClock()
    limiter = RateLimiter(clock=clock.time, sleep=clock.sleep)
    for _ in range(3):
        limiter.wait("192.0.2.1")  # whatever the port
    limiter.wait("192.0.2.2")  # another host does not wait
    assert clock.slept == [1.0, 1.0]


def test_the_brake_cannot_be_loosened() -> None:
    with pytest.raises(ValueError, match="cannot be shorter"):
        RateLimiter(interval=0.1)
