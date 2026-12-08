"""Probe every endpoint of the list, politely, and collect what each said."""

import ssl
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial

from twinlock.adapters.probe import certificates, network
from twinlock.adapters.probe.hello import FULL_OFFER, PQ_ONLY_OFFER, client_hello
from twinlock.adapters.probe.limiter import RateLimiter
from twinlock.core.probe import (
    ProbeResult,
    judge_certificates,
    judge_key_exchange,
    judge_pq_support,
)
from twinlock.core.targets import Endpoint

DEFAULT_REPEAT = 2  # a load balancer may answer differently each time
TIMEOUT = 5.0
MAX_WORKERS = 8


@dataclass(frozen=True, slots=True)
class Step:
    what: str


def plan(repeat: int = DEFAULT_REPEAT) -> list[Step]:
    """The connections made to each endpoint, in order (shown by --dry-run)."""
    return [
        *(Step(f"ClientHello offering post-quantum and classical groups ({n + 1}/{repeat})")
          for n in range(repeat)),
        Step("ClientHello offering only post-quantum groups"),
        Step("TLS 1.2 handshake, to see whether the server still accepts it"),
        Step("TLS handshake to read the certificate chain"),
    ]  # fmt: skip


def probe(
    endpoint: Endpoint,
    limiter: RateLimiter,
    repeat: int = DEFAULT_REPEAT,
    timeout: float = TIMEOUT,
) -> ProbeResult:
    r = ProbeResult(host=endpoint.host, port=endpoint.port, sni=endpoint.sni)
    try:
        address = r.address = network.resolve(endpoint.host, endpoint.port)
    except OSError as err:
        r.reason = "unresolved"
        r.errors.append(f"could not resolve the name: {err.strerror or err}")
        return r
    key = (address, endpoint.port)

    def connect[T](call: Callable[[], T]) -> T:
        limiter.wait(address)  # one connection per second per host, whatever the port
        return call()

    for _ in range(repeat):
        record = client_hello(FULL_OFFER, endpoint.sni)
        r.answers.append(connect(partial(network.send_hello, key[0], key[1], record, timeout)))
    judge_key_exchange(r, FULL_OFFER)
    if r.reason == "no_answer" and all(a.kind in ("refused", "no_answer") for a in r.answers):
        return r  # nobody there: do not knock again
    record = client_hello(PQ_ONLY_OFFER, endpoint.sni)
    r.pq_only = connect(partial(network.send_hello, key[0], key[1], record, timeout))
    r.pq_supported = judge_pq_support(r.pq_only)
    r.tls13 = _tls13(r)
    r.tls12 = connect(
        lambda: network.handshake_works(*key, endpoint.sni, ssl.TLSVersion.TLSv1_2, timeout)
    )
    try:
        chain, r.chain_complete = connect(
            lambda: network.certificate_chain(*key, endpoint.sni, timeout)
        )
        r.certificates = [certificates.describe(der) for der in chain]
    except (OSError, ValueError) as err:
        r.errors.append(f"could not read the certificate chain: {err}")
    r.certificate_state = judge_certificates(r.certificates, r.chain_complete is not False)
    return r


def _tls13(r: ProbeResult) -> bool | None:
    versions = {a.version for a in [*r.answers, r.pq_only] if a is not None and a.version}
    if 0x0304 in versions:
        return True
    if versions:
        return False  # it answered, and chose an older version
    return None


def probe_all(
    endpoints: list[Endpoint],
    repeat: int = DEFAULT_REPEAT,
    timeout: float = TIMEOUT,
    limiter: RateLimiter | None = None,
) -> list[ProbeResult]:
    limiter = limiter or RateLimiter()
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        return list(pool.map(lambda e: probe(e, limiter, repeat, timeout), endpoints))
