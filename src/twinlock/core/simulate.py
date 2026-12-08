"""What breaks if the cryptography changes: a fast model of a handshake over a link.

For each link it works out how long a connection takes until the first answer
arrives (median and 95th percentile), how many bytes go each way, how often
it fails and why. It is a formula, not a packet simulator, so a whole network
is done in seconds; docs/simulator/README.md explains it and the lab
(tools/lab) checks it against real connections.

The model, for TLS 1.3 over TCP (the client sends its request with its
Finished, so the answer arrives one round trip after the handshake):

    time = TCP handshake (1 RTT)
         + ClientHello up
         + server flight down, in slow-start rounds: the first window holds
           10 segments (RFC 6928); each extra round waits for one RTT
         + client flight and request up, answer down (1 RTT)
         + time to put the bytes on the link at its speed
         + losses: a lost segment costs one RTT when later segments reveal it,
           a tail loss probe (2 RTT) when it is the last one, and the
           retransmission timeout (1 s for the SYN, RFC 6298) when that is lost too

Over UDP (QUIC, DTLS) a lost datagram waits for the probe timer, about 1 s
(RFC 9002, RFC 9147), and a QUIC server may send at most three times what it
received before the client answers (RFC 9000, section 8.1). QUIC needs
datagrams of 1,200 bytes (RFC 9000, section 14).

Randomness comes from one seed. Each packet gets its own draw, and the
number of times it is lost grows with the loss rate for that same draw, so
more loss or less speed can never give a better result.
"""

import hashlib
import math
import struct
from dataclasses import dataclass, field

from twinlock.core.links import Links, Profile, Value
from twinlock.core.twin import Snapshot, service_id

# Public key and signature sizes in bytes. ECDSA P-256: SEC 1 point and DER
# signature. ML-DSA: FIPS 204, table 2.
SIGNATURES: dict[str, tuple[int, int]] = {
    "ecdsa-p256": (65, 72),
    "ml-dsa-44": (1312, 2420),
    "ml-dsa-65": (1952, 3309),
    "ml-dsa-87": (2592, 4627),
}
# Key shares in bytes (client, server). X25519: RFC 7748. X25519MLKEM768:
# draft-ietf-tls-ecdhe-mlkem (ML-KEM-768 encapsulation key 1,184 and
# ciphertext 1,088, FIPS 203, plus 32 bytes of X25519). A client offering the
# hybrid also sends an X25519 share, as browsers and Go do.
KEMS: dict[str, tuple[int, int]] = {
    "x25519": (32, 32),
    "x25519mlkem768": (1216 + 32 + 4, 1120),
}
CHAINS = {"short": 1, "full": 2}  # intermediates sent besides the leaf

# Message sizes in bytes, besides keys and signatures (TLS 1.3, RFC 8446).
# Worked out from Go's messages; checked against the lab's byte counts.
CLIENT_HELLO = 260
SERVER_HELLO = 128
ENCRYPTED_EXTENSIONS = 40
CERTIFICATE_REQUEST = 60
CERTIFICATE_BASE = 260  # a certificate without its key and signature
FINISHED = 58
TICKETS = 250  # session tickets the server sends after the handshake
RECORD = 22  # TLS 1.3 record header and tag

HEADERS = 52  # IPv4 (20) + TCP (20) + timestamps (12)
UDP_HEADERS = 28  # IPv4 (20) + UDP (8)
INITIAL_WINDOW = 10  # segments, RFC 6928 (Linux TCP_INIT_CWND)
SYN_TIMEOUT = 1.0  # seconds, RFC 6298 (Linux TCP_TIMEOUT_INIT)
MIN_RTO = 0.2  # seconds, Linux TCP_RTO_MIN
UDP_PROBE = 1.0  # seconds: QUIC initial PTO (RFC 9002), DTLS 1.3 timer (RFC 9147)
QUIC_MIN_DATAGRAM = 1200
QUIC_AMPLIFICATION = 3

# Chosen before the lab ran. Only the lab's calibration runs may be used to
# change them, never the exam (docs/simulator/calibration.md, decision 54).
CALIBRATION = {"overhead_ms": 2.0, "link_factor": 1.0}

TRIALS = 400


@dataclass(frozen=True, slots=True)
class Change:
    """The cryptography to try: key exchange, signatures, chain, client certificate."""

    kem: str = "x25519mlkem768"
    signature: str = "ecdsa-p256"
    chain: str = "short"
    client_cert: bool = False
    # A way to make the handshake smaller: "resumption" (a TLS 1.3 session ticket:
    # no certificates or signatures, RFC 8446 section 2.2) or "compression"
    # (certificate compression, RFC 8879).
    remedy: str = "none"

    def __post_init__(self) -> None:
        if self.remedy not in {"none", "resumption", "compression"}:
            raise ValueError("remedy must be none, resumption or compression")
        if self.kem not in KEMS:
            raise ValueError(f"key exchange must be one of {', '.join(KEMS)}")
        if self.signature not in SIGNATURES:
            raise ValueError(f"signature must be one of {', '.join(SIGNATURES)}")
        if self.chain not in CHAINS:
            raise ValueError(f"chain must be one of {', '.join(CHAINS)}")

    @property
    def name(self) -> str:
        parts = [self.kem, self.signature, f"{self.chain} chain"]
        if self.client_cert:
            parts.append("client certificate")
        if self.remedy != "none":
            words = {"resumption": "session resumption", "compression": "certificate compression"}
            parts.append(f"with {words[self.remedy]}")
        return ", ".join(parts)


TODAY = Change("x25519", "ecdsa-p256", "short", False)

# The changes the interface offers, from the smallest to the largest.
PRESETS: dict[str, Change] = {
    "hybrid": Change("x25519mlkem768", "ecdsa-p256"),
    "hybrid-mldsa44": Change("x25519mlkem768", "ml-dsa-44"),
    "hybrid-mldsa65": Change("x25519mlkem768", "ml-dsa-65"),
    "hybrid-mldsa87-full": Change("x25519mlkem768", "ml-dsa-87", "full"),
}


@dataclass(frozen=True, slots=True)
class Flights:
    """Bytes each side sends, in the order they go."""

    client_hello: int
    server: int
    client: int
    answer: int

    @property
    def up(self) -> int:
        return self.client_hello + self.client

    @property
    def down(self) -> int:
        return self.server + self.answer


def _certificate(signature: str) -> int:
    key, sig = SIGNATURES[signature]
    return CERTIFICATE_BASE + key + sig


PSK_EXTENSION = 250  # a session ticket and its binder in the ClientHello (assumed)
# Certificate compression (RFC 8879) shrinks names and extensions, not keys or
# signatures, which look random. Share of the rest that remains (assumed).
COMPRESSED_REST = 0.5


def flights(change: Change) -> Flights:
    """The bytes of a TLS 1.3 handshake with this cryptography, plus a 1-byte request and answer."""
    client_share, server_share = KEMS[change.kem]
    sig = SIGNATURES[change.signature][1]
    answer = TICKETS + 1 + RECORD
    if change.remedy == "resumption":
        # PSK with (EC)DHE: key shares, but no certificate, request or signature.
        server = SERVER_HELLO + server_share + 6 + ENCRYPTED_EXTENSIONS + FINISHED + 3 * RECORD
        client = FINISHED + RECORD + 1 + RECORD
        return Flights(CLIENT_HELLO + client_share + PSK_EXTENSION, server, client, answer)
    certificate = _certificate(change.signature)
    if change.remedy == "compression":
        key, signature = SIGNATURES[change.signature]
        certificate = key + signature + math.ceil(CERTIFICATE_BASE * COMPRESSED_REST) + 4
    chain = (1 + CHAINS[change.chain]) * (certificate + 5) + 8
    server = (
        SERVER_HELLO
        + server_share
        + ENCRYPTED_EXTENSIONS
        + (CERTIFICATE_REQUEST if change.client_cert else 0)
        + chain
        + 8
        + sig
        + FINISHED
        + 4 * RECORD
    )
    client = FINISHED + RECORD + 1 + RECORD
    if change.client_cert:
        client += certificate + 13 + 8 + sig + 2 * RECORD
    return Flights(CLIENT_HELLO + client_share, server, client, answer)


@dataclass(frozen=True, slots=True)
class Outcome:
    """What a change does to one link."""

    median_ms: float
    p95_ms: float  # math.inf when more than 5% of attempts fail
    failure: float  # share of attempts that fail
    bytes_up: int
    bytes_down: int
    round_trips: int  # without losses
    cause: str  # code, see CAUSES
    origin: str = "modelled"

    def as_dict(self) -> dict[str, object]:
        return {
            "median_ms": None if math.isinf(self.median_ms) else round(self.median_ms, 1),
            "p95_ms": None if math.isinf(self.p95_ms) else round(self.p95_ms, 1),
            "failure": round(self.failure, 4),
            "bytes_up": self.bytes_up,
            "bytes_down": self.bytes_down,
            "round_trips": self.round_trips,
            "cause": self.cause,
            "origin": self.origin,
        }


CAUSES = {
    "none": "nothing changes",
    "bytes": "more bytes on a slow link",
    "round_trip": "the server's answer no longer fits in the first window: one more round trip",
    "losses": "more packets, so more of them are lost and resent",
    "timeout": "the connection takes longer than the client waits",
    "split_hello": "the ClientHello needs two packets and something on the way drops it",
    "quic_mtu": "the link cannot carry the 1,200-byte packets QUIC needs",
    "amplification": "the QUIC server must wait for the client before sending its certificates",
    "profile_unknown": "the kind of link is not known, so neither is the answer",
    "profile_ambiguous": "a satellite link of unsaid kind: the answer differs between "
    "geostationary and narrowband satellite; say which in the alias file",
    "already_fails": "it already fails today, and still fails after the change",
    "not_modelled": "the simulator does not model this protocol yet",
}


def _draw(seed: int, trial: int, packet: int) -> float:
    """A uniform number in (0, 1] for one packet of one trial, the same for every loss rate."""
    digest = hashlib.blake2b(struct.pack("<qqq", seed, trial, packet), digest_size=8).digest()
    return (int.from_bytes(digest, "little") + 1) / 2**64


def _losses(u: float, loss: float) -> int:
    """How many times a packet is lost before it gets through: geometric, monotone in loss."""
    if loss <= 0:
        return 0
    return int(math.log(u) / math.log(loss))


def _backoff(first: float, times: int) -> float:
    """Total waiting for `times` losses with a timer that doubles each time."""
    return first * float(2**times - 1)


def _segments(size: int, mss: int) -> int:
    return max(1, math.ceil(size / mss))


def _rounds(segments: int, window: int = INITIAL_WINDOW) -> list[int]:
    """Segments sent in each slow-start round."""
    out: list[int] = []
    while segments > 0:
        out.append(min(window, segments))
        segments -= window
        window *= 2
    return out


@dataclass(slots=True)
class _Trial:
    seed: int
    trial: int
    loss: float
    rtt: float
    packet: int = 0
    lost: bool = False

    def flight(self, segments: int, tail_probe: float) -> float:
        """Extra time to get a group of segments across, given their losses."""
        extra = 0.0
        for i in range(segments):
            n = _losses(_draw(self.seed, self.trial, self.packet), self.loss)
            self.packet += 1
            if n == 0:
                continue
            self.lost = True
            first = self.rtt if i < segments - 1 else tail_probe
            rto = self.rtt + max(2 * self.rtt, MIN_RTO)
            extra = max(extra, first + _backoff(rto, n - 1))
        return extra


def _transfer(size: int, mbps: float, packets: int, headers: int) -> float:
    return (size + packets * headers) * 8 / (mbps * 1e6) * CALIBRATION["link_factor"]


def _tcp(profile: Profile, f: Flights, seed: int, trials: int) -> tuple[list[float], int, bool]:
    rtt = profile.rtt_ms.value / 1000
    loss = profile.loss.value
    mss = int(profile.mtu.value) - HEADERS
    up, down = profile.up_mbps.value, profile.down_mbps.value
    ch = _segments(f.client_hello, mss)
    server_rounds = _rounds(_segments(f.server, mss))
    client = _segments(f.client, mss)
    answer = _segments(f.answer, mss)
    base_rtts = 3 + len(server_rounds) - 1
    times: list[float] = []
    lossy = False
    for trial in range(trials):
        t = _Trial(seed, trial, loss, rtt)
        # TCP handshake: SYN and SYN-ACK, each resent after 1 s, then 2 s...
        syn = _losses(_draw(seed, trial, 0), loss) + _losses(_draw(seed, trial, 1), loss)
        t.packet = 2
        total = rtt + _backoff(SYN_TIMEOUT, syn)
        tail = 2 * rtt + MIN_RTO  # a lone segment: tail loss probe with delayed ACK
        total += _transfer(f.client_hello, up, ch, HEADERS) + rtt / 2 + t.flight(ch, tail)
        sent = 0
        for i, n in enumerate(server_rounds):
            chunk = f.server * n // sum(server_rounds)
            sent += chunk
            wire = _transfer(chunk, down, n, HEADERS)
            last = i == len(server_rounds) - 1
            total += (wire if last else max(rtt, wire)) + t.flight(n, 2 * rtt)
        total += rtt / 2
        total += _transfer(f.client, up, client, HEADERS) + rtt / 2 + t.flight(client, tail)
        total += _transfer(f.answer, down, answer, HEADERS) + rtt / 2 + t.flight(answer, tail)
        total += CALIBRATION["overhead_ms"] / 1000
        lossy = lossy or t.lost or syn > 0
        times.append(total)
    return times, base_rtts, lossy


def _udp(
    profile: Profile, f: Flights, seed: int, trials: int, quic: bool = True
) -> tuple[list[float], int, bool]:
    """QUIC, or DTLS 1.3 with quic=False (no 1,200-byte minimum, no amplification limit)."""
    rtt = profile.rtt_ms.value / 1000
    loss = profile.loss.value
    size = int(profile.mtu.value) - UDP_HEADERS
    up, down = profile.up_mbps.value, profile.down_mbps.value
    hello = max(f.client_hello, QUIC_MIN_DATAGRAM) if quic else f.client_hello
    first = _segments(hello, size)
    server = _segments(f.server, size)
    # Before the client answers, a QUIC server may send three times what it got.
    waits = max(0, math.ceil(f.server / (QUIC_AMPLIFICATION * first * size)) - 1) if quic else 0
    client = _segments(f.client, size)
    base_rtts = 2 + waits
    times: list[float] = []
    lossy = False
    for trial in range(trials):
        packet = 0
        total = 0.0
        for count, mbps, bytes_ in (
            (first, up, hello),
            (server, down, f.server),
            (client, up, f.client),
        ):
            worst = 0
            for _ in range(count):
                worst = max(worst, _losses(_draw(seed, trial, packet), loss))
                packet += 1
            lossy = lossy or worst > 0
            total += (
                _transfer(bytes_, mbps, count, UDP_HEADERS) + rtt / 2 + _backoff(UDP_PROBE, worst)
            )
        total += waits * rtt + rtt / 2 + CALIBRATION["overhead_ms"] / 1000
        times.append(total)
    return times, base_rtts, lossy


def _percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, math.ceil(q * len(ordered)) - 1))]


def simulate(
    profile: Profile,
    change: Change,
    *,
    timeout_s: float = 30.0,
    transport: str = "tcp",
    split_hello_dropped: bool = False,
    seed: int = 0,
    trials: int = TRIALS,
) -> Outcome:
    """One link, one change: time, bytes, failures and the main cause.

    transport is tcp (TLS 1.3), quic (also "udp") or dtls (DTLS 1.3).
    """
    if transport == "udp":
        transport = "quic"
    if transport not in {"tcp", "quic", "dtls"}:
        raise ValueError("transport must be tcp, quic or dtls")
    f = flights(change)
    if transport == "quic" and profile.mtu.value - UDP_HEADERS < QUIC_MIN_DATAGRAM:
        return Outcome(math.inf, math.inf, 1.0, f.up, f.down, 0, "quic_mtu")
    if split_hello_dropped and f.client_hello > profile.mtu.value - HEADERS:
        return Outcome(math.inf, math.inf, 1.0, f.up, f.down, 0, "split_hello")
    if transport == "tcp":
        times, rtts, lossy = _tcp(profile, f, seed, trials)
    else:
        times, rtts, lossy = _udp(profile, f, seed, trials, quic=transport == "quic")
    failed = sum(1 for t in times if t > timeout_s)
    failure = failed / len(times)
    median = _percentile(times, 0.5)
    p95 = math.inf if failure > 0.05 else _percentile(times, 0.95)
    return Outcome(
        median * 1000, p95 * 1000, failure, f.up, f.down, rtts, "none" if not lossy else "losses"
    )


@dataclass(frozen=True, slots=True)
class Verdict:
    """How a change compares with today on one link."""

    result: str  # works, slower, breaks, unknown
    cause: str
    today: Outcome | None
    after: Outcome | None
    detail: dict[str, Value] = field(default_factory=dict)


def compare(
    links: Links,
    profile: Profile | None,
    change: Change,
    *,
    kind: str | None = None,
    transport: str = "tcp",
    split_hello_dropped: bool = False,
    seed: int = 0,
    trials: int = TRIALS,
) -> Verdict:
    """Today against the change, for one kind of link. Unknown link, unknown answer."""
    if profile is None:
        return Verdict("unknown", "profile_unknown", None, None)
    timeout = links.timeout(kind)
    # The model reads up to this much short of the lab: leave that room before the timeout.
    margin = links.model_margin
    kwargs = {
        "timeout_s": timeout.value / (1 + margin.value),
        "transport": transport,
        "split_hello_dropped": split_hello_dropped,
        "seed": seed,
        "trials": trials,
    }
    today = simulate(profile, TODAY, **kwargs)  # type: ignore[arg-type]
    after = simulate(profile, change, **kwargs)  # type: ignore[arg-type]
    detail = {
        "rtt_ms": profile.rtt_ms,
        "down_mbps": profile.down_mbps,
        "up_mbps": profile.up_mbps,
        "loss": profile.loss,
        "mtu": profile.mtu,
        "timeout_s": timeout,
        "model_margin": margin,
    }
    if after.cause in {"quic_mtu", "split_hello"}:
        return Verdict("breaks", after.cause, today, after, detail)
    if after.failure >= links.breaks_when.value:
        # It does not work after the change, whether or not it worked before.
        if today.failure >= links.breaks_when.value:
            return Verdict("breaks", "already_fails", today, after, detail)
        limit = timeout.value / (1 + margin.value)
        cause = "timeout" if after.failure >= 0.5 or after.median_ms / 1000 > limit else "losses"
        return Verdict("breaks", cause, today, after, detail)
    ratio = after.median_ms / today.median_ms if today.median_ms > 0 else 1.0
    cause = _cause(today, after, transport)
    if ratio >= links.slower_when.value:
        return Verdict("slower", cause, today, after, detail)
    return Verdict("works", cause if ratio > 1.05 else "none", today, after, detail)


def _cause(today: Outcome, after: Outcome, transport: str) -> str:
    if after.round_trips > today.round_trips:
        return "amplification" if transport in {"udp", "quic"} else "round_trip"
    if after.p95_ms > today.p95_ms * 1.5 and after.median_ms < today.median_ms * 1.2:
        return "losses"
    if after.median_ms > today.median_ms * 1.05:
        return "bytes"
    return "none"


# Protocols the model knows: TLS 1.3 over TCP, QUIC and DTLS over UDP.
MODELLED = {("tls", "tcp"): "tcp", ("quic", "udp"): "quic", ("dtls", "udp"): "dtls"}


@dataclass(frozen=True, slots=True)
class LinkVerdict:
    """What a change does to one client's link to one service."""

    client: str
    client_key: str
    client_kind: str | None
    service: str
    service_key: tuple[str, int, str, str]
    profile: str  # the twin's link profile
    verdict: Verdict


def what_if(
    snapshot: Snapshot,
    kinds: dict[str, str | None],
    links: Links,
    change: Change,
    *,
    split_hello_dropped: bool = False,
    seed: int = 0,
    trials: int = TRIALS,
) -> list[LinkVerdict]:
    """Every active link of the twin under a change. Equal links are worked out once."""
    cache: dict[tuple[str, str, str | None], Verdict] = {}
    out: list[LinkVerdict] = []
    for client, service in sorted(snapshot.links):
        view = snapshot.services[service]
        twin_profile = snapshot.profiles.get((client, service), "unknown")
        kind = kinds.get(client)
        transport = MODELLED.get((view.protocol, view.transport))
        key = (twin_profile, transport or f"{view.protocol}/{view.transport}", kind)
        if key not in cache:
            if transport is None:
                cache[key] = Verdict("unknown", "not_modelled", None, None)
            else:
                timeout_kind = kind if kind in links.timeout_s else None
                options: list[Profile | None] = list(links.for_twin_all(twin_profile)) or [None]
                verdicts = [
                    compare(links, p, change, kind=timeout_kind, transport=transport,
                            split_hello_dropped=split_hello_dropped, seed=seed, trials=trials)
                    for p in options
                ]  # fmt: skip
                cache[key] = _agree(verdicts)
        out.append(
            LinkVerdict(
                snapshot.machines.get(client, client),
                client,
                kind,
                view.name,
                service,
                twin_profile,
                cache[key],
            )
        )
    return out


def _agree(verdicts: list[Verdict]) -> Verdict:
    """One verdict from several possible kinds of link: the same answer, or not known."""
    if len({v.result for v in verdicts}) == 1:
        return verdicts[-1]  # the last kind listed is the slowest
    return Verdict("unknown", "profile_ambiguous", None, None)


@dataclass(frozen=True, slots=True)
class Case:
    """Links that behave alike under a change: same kind of link, machine and transport."""

    id: str
    profile: str
    kind: str | None
    transport: str
    links: int
    verdict: Verdict


def cases(results: list[LinkVerdict]) -> tuple[list[Case], dict[tuple[str, str], str]]:
    """Group link verdicts into cases; and which case each (client key, service) link is in."""
    found: dict[str, Case] = {}
    which: dict[tuple[str, str], str] = {}
    for r in results:
        _, _, transport, protocol = r.service_key
        modelled = MODELLED.get((protocol, transport))
        carried = modelled or f"{protocol}/{transport}"
        cid = f"{r.profile}|{r.client_kind or ''}|{carried}"
        old = found.get(cid)
        found[cid] = Case(cid, r.profile, r.client_kind, carried, (old.links if old else 0) + 1,
                          r.verdict)  # fmt: skip
        which[(r.client_key, service_id(r.service_key))] = cid
    order = {"breaks": 0, "slower": 1, "unknown": 2, "works": 3}
    return sorted(found.values(), key=lambda c: (order[c.verdict.result], c.id)), which


def describe(change: Change, *, split_hello_dropped: bool = False) -> str:
    extra = ", ClientHellos split in two are dropped on the way" if split_hello_dropped else ""
    return change.name + extra
