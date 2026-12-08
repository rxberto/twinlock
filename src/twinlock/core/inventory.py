"""Join what captures and probes saw into one inventory of services.

One asset per service (address, transport and port), whatever the number of
sources that saw it. Counts are measured; the urgency order is a rule we
chose (documented below), so the report labels it as assumed.

What Twinlock cannot know (what the data is worth, how it is classified,
where the machine physically is) stays empty: the report shows it as "to be
completed" instead of guessing.
"""

from dataclasses import dataclass, field

from twinlock.core.probe import ProbeResult
from twinlock.core.verdict import CLASSICAL, PQ, UNKNOWN, Result


@dataclass(slots=True)
class Asset:
    address: str
    port: int
    transport: str  # tcp or udp
    protocols: set[str] = field(default_factory=set)  # tls, ssh, quic
    names: set[str] = field(default_factory=set)  # server names seen or listed (untrusted)
    clients: set[str] = field(default_factory=set)  # who was seen connecting: dependencies
    connections: int = 0  # handshakes seen in captures
    states: list[str] = field(default_factory=list)  # every key exchange verdict seen
    reasons: set[str] = field(default_factory=set)
    groups: set[str] = field(default_factory=set)
    versions: set[str] = field(default_factory=set)
    alerts: set[str] = field(default_factory=set)
    hints: set[str] = field(default_factory=set)
    probe: ProbeResult | None = None
    sources: set[str] = field(default_factory=set)

    @property
    def key(self) -> tuple[str, str, int]:
        return (self.address, self.transport, self.port)

    @property
    def state(self) -> str:
        """Any classical answer makes the service classical. It is post-quantum only
        if every answer was: one connection that could not be judged is a doubt,
        and a doubt is unknown."""
        if CLASSICAL in self.states:
            return CLASSICAL
        if self.states and all(s == PQ for s in self.states):
            return PQ
        return UNKNOWN

    @property
    def certificate_state(self) -> str:
        return self.probe.certificate_state if self.probe else UNKNOWN

    @property
    def failed(self) -> bool:
        return "failed" in self.reasons

    @property
    def expired_certificate(self) -> bool:
        return bool(self.probe and any(c.expired for c in self.probe.certificates))


@dataclass(slots=True)
class Inventory:
    assets: dict[tuple[str, str, int], Asset] = field(default_factory=dict)
    sources: list[str] = field(default_factory=list)

    def asset(self, address: str, transport: str, port: int) -> Asset:
        key = (address, transport, port)
        if key not in self.assets:
            self.assets[key] = Asset(address, port, transport)
        return self.assets[key]

    def add_scan(self, source: str, results: list[Result]) -> None:
        self.sources.append(source)
        for r in results:
            a = self.asset(r.server, "udp" if r.protocol == "quic" else "tcp", r.port)
            a.sources.add(source)
            a.protocols.add(r.protocol)
            a.connections += 1
            a.clients.add(r.client)
            if r.sni and not r.ech:
                a.names.add(r.sni)
            a.states.append(r.state)
            a.reasons.add(r.reason)
            if r.group:
                a.groups.add(r.group)
            if r.version:
                a.versions.add(r.version)
            if r.alert:
                a.alerts.add(r.alert)
            if r.hint:
                a.hints.add(r.hint)

    def add_probe(self, source: str, results: list[ProbeResult]) -> None:
        self.sources.append(source)
        for p in results:
            # A name that did not resolve was not contacted, but it is on the
            # user's list: it stays in the inventory, as unknown, under its name.
            a = self.asset(p.address or p.host, "tcp", p.port)
            a.sources.add(source)
            a.protocols.add("tls")
            if p.sni:
                a.names.add(p.sni)
            a.probe = p
            a.states.append(p.state)
            a.reasons.add(p.reason)
            if p.group:
                a.groups.add(p.group)
            a.versions |= {v for v, ok in (("TLS 1.3", p.tls13), ("TLS 1.2", p.tls12)) if ok}
            if p.alert:
                a.alerts.add(p.alert)

    def ordered(self) -> list[Asset]:
        """Most urgent first (see URGENCY)."""
        return sorted(self.assets.values(), key=urgency)


# The urgency rule (assumed, not measured): classical key exchanges first,
# because traffic recorded today can be decrypted later; then services that
# fail outright; then the ones we could not judge; then the post-quantum ones.
# Inside each group, the most used first, then expired certificates.
_RANK = {CLASSICAL: 0, "failed": 1, UNKNOWN: 2, PQ: 3}
URGENCY = (
    "classical key exchange first, then failed handshakes, then unknown, then post-quantum; "
    "within each, the services with most connections and clients first"
)


def urgency(a: Asset) -> tuple[int, int, int, bool, tuple[str, str, int]]:
    rank = _RANK["failed"] if a.failed and a.state == UNKNOWN else _RANK[a.state]
    return (rank, -a.connections, -len(a.clients), not a.expired_certificate, a.key)


def needs_change(a: Asset) -> bool:
    """Its key exchange is classical, or it fails outright: someone has to act."""
    return a.state == CLASSICAL or (a.state == UNKNOWN and a.failed)
