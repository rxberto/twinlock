"""The twin's rules: what a sighting is, who is who, what is still alive, what changed.

The twin remembers sightings: one handshake in a capture, or one probe
answer, at one moment, from one source. Everything else (machines, services,
links, their state on a given day) is worked out from them, so the same
sightings always give the same twin, and importing them twice changes nothing.

Rules that are not obvious:

- A machine is its address, unless the user's alias file says otherwise. A
  name seen on that address (SNI, probe target) is a label, not an identity,
  because one address can serve many names, and any client can send any SNI.
- Many machines can hide behind one address (NAT). Behind an address the
  alias file lists as shared, only names tell machines apart, and two machines
  the alias file keeps apart are never merged.
- What is not seen for `forget_after` days is inactive: it stops counting,
  but its history stays, and it comes back with it if seen again.
- On a given day, every sighting inside the window counts. A service is pq
  only if every one of them is pq: one classical sighting keeps it classical
  until it is forgotten.
"""

import ipaddress
import tomllib
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from twinlock.core.verdict import CLASSICAL, PQ, UNKNOWN

DEFAULT_FORGET_DAYS = 30


@dataclass(frozen=True, slots=True)
class CertificateFact:
    subject: str
    signature_algorithm: str
    key_algorithm: str
    key_size: int | None
    not_after: str
    state: str


@dataclass(frozen=True, slots=True)
class Sighting:
    """One thing seen at one moment, by one source."""

    at: datetime  # timezone-aware, UTC
    source: str
    server: str  # address, or the listed name if it never resolved
    port: int
    transport: str  # tcp or udp
    protocol: str  # tls, ssh, quic
    client: str | None  # None for a probe: the probing machine is not part of the network
    names: tuple[str, ...]
    state: str
    reason: str
    group: str | None = None
    version: str | None = None
    certificate: CertificateFact | None = None


# ---------------------------------------------------------------- identity


class AliasError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class AliasMachine:
    name: str
    addresses: tuple[str, ...] = ()
    names: tuple[str, ...] = ()
    kind: str | None = None
    secrecy_years: float | None = None  # how long its data must stay secret (declared)


@dataclass(frozen=True, slots=True)
class Place:
    """Where a network's machines are, and which satellites they use (for the simulator)."""

    latitude: float
    longitude: float
    timezone: str = "UTC"
    orbits: str | None = None  # stored element sets of a low-orbit constellation, by name
    geo_longitude: float | None = None  # longitude of a geostationary satellite
    timeout_s: float | None = None  # how long its machines wait for a connection (declared)


@dataclass(frozen=True, slots=True)
class Network:
    cidr: ipaddress.IPv4Network | ipaddress.IPv6Network
    name: str
    profile: str | None  # link profile of clients in this network: fibre, 4g, satellite...
    kind: str | None  # kind of the machines in it, if the user says so
    place: Place | None = None


@dataclass(slots=True)
class Aliases:
    machines: list[AliasMachine] = field(default_factory=list)
    networks: list[Network] = field(default_factory=list)
    shared: frozenset[str] = frozenset()  # addresses with many machines behind (NAT)

    def machine_for(
        self, address: str, names: tuple[str, ...], *, probed: bool = False
    ) -> AliasMachine | None:
        """An address that is not shared decides. Otherwise a name can, if it is trusted.

        A name from a probe is trusted: the probe resolved it itself. A name a
        client sent (SNI) only counts behind a shared address, or for a machine
        the alias file gives no addresses: anyone can send any name.
        """
        if address not in self.shared:
            for m in self.machines:
                if address in m.addresses:
                    return m
        trusted = probed or address in self.shared
        for m in self.machines:
            if any(n in m.names for n in names) and (trusted or not m.addresses):
                return m
        return None

    def owner_of(self, name: str) -> AliasMachine | None:
        return next((m for m in self.machines if name in m.names), None)

    def network_for(self, address: str) -> Network | None:
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return None
        best = None
        for n in self.networks:
            inside = ip.version == n.cidr.version and ip in n.cidr
            if inside and (best is None or n.cidr.prefixlen > best.cidr.prefixlen):
                best = n
        return best


# Link profiles, from the least to the most exposed: a link takes the most
# exposed of its two ends. "satellite" is a satellite link of unsaid kind.
PROFILES = (
    "lan", "wifi", "fibre", "adsl", "internet", "4g", "5g",
    "leo", "satellite", "geo", "iot_satellite", "unknown",
)  # fmt: skip
_ALIAS_KEYS = {"machine", "network", "shared"}
_MACHINE_KEYS = {"name", "addresses", "names", "kind", "secrecy_years"}
_PLACE_KEYS = {"latitude", "longitude", "timezone", "orbits", "geo_longitude", "timeout_s"}
_NETWORK_KEYS = {"cidr", "name", "profile", "kind", *_PLACE_KEYS}


def parse_aliases(text: str) -> Aliases:
    """Read the alias file (TOML). See examples/aliases.toml."""
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError as err:
        raise AliasError(f"not valid TOML: {err}") from err
    unknown = set(doc) - _ALIAS_KEYS
    if unknown:
        raise AliasError(f"unknown section {sorted(unknown)[0]!r}")
    out = Aliases(shared=frozenset(_strings(doc.get("shared", []), "shared")))
    seen: dict[str, str] = {}
    for n, m in enumerate(doc.get("machine", []), 1):
        where = f"machine {n}"
        _keys(m, _MACHINE_KEYS, where)
        name = m.get("name")
        if not isinstance(name, str) or not name:
            raise AliasError(f"{where}: needs a name")
        secrecy = m.get("secrecy_years")
        if secrecy is not None and (
            isinstance(secrecy, bool) or not isinstance(secrecy, int | float) or secrecy < 0
        ):
            raise AliasError(f"{where}: secrecy_years must be a number of years")
        machine = AliasMachine(
            name=name,
            addresses=tuple(_strings(m.get("addresses", []), where)),
            names=tuple(_strings(m.get("names", []), where)),
            kind=_optional_string(m.get("kind"), where),
            secrecy_years=float(secrecy) if secrecy is not None else None,
        )
        for address in machine.addresses:
            _address(address, where)
            if address in seen and address not in out.shared:
                raise AliasError(
                    f"{where}: {address} already belongs to {seen[address]!r}; if several "
                    f"machines share it (NAT), list it under shared"
                )
            seen[address] = name
        out.machines.append(machine)
    for n, net in enumerate(doc.get("network", []), 1):
        where = f"network {n}"
        _keys(net, _NETWORK_KEYS, where)
        try:
            cidr = ipaddress.ip_network(str(net.get("cidr")), strict=False)
        except ValueError as err:
            raise AliasError(f"{where}: {err}") from err
        profile = _optional_string(net.get("profile"), where)
        if profile is not None and profile not in PROFILES:
            raise AliasError(f"{where}: profile must be one of {', '.join(PROFILES)}")
        out.networks.append(
            Network(
                cidr, str(net.get("name", cidr)), profile,
                _optional_string(net.get("kind"), where), _place(net, where),
            )
        )  # fmt: skip
    for address in out.shared:
        _address(address, "shared")
    return out


def _place(net: dict[str, object], where: str) -> Place | None:
    if not any(k in net for k in _PLACE_KEYS):
        return None

    def number(key: str, low: float, high: float) -> float:
        value = net.get(key)
        if (
            isinstance(value, bool)
            or not isinstance(value, int | float)
            or not low <= value <= high
        ):
            raise AliasError(f"{where}: {key} must be a number from {low:g} to {high:g}")
        return float(value)

    latitude, longitude = number("latitude", -90, 90), number("longitude", -180, 180)
    zone = _optional_string(net.get("timezone"), where) or "UTC"
    try:
        ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError):
        raise AliasError(
            f"{where}: unknown timezone {zone!r} (use a name like Europe/Madrid)"
        ) from None
    orbits = _optional_string(net.get("orbits"), where)
    if orbits is not None and not orbits.replace("-", "").replace("_", "").isalnum():
        raise AliasError(f"{where}: orbits names a stored constellation, such as orbcomm")
    geo = number("geo_longitude", -180, 180) if "geo_longitude" in net else None
    timeout = number("timeout_s", 1, 3600) if "timeout_s" in net else None
    return Place(latitude, longitude, zone, orbits, geo, timeout)


def _keys(table: object, allowed: set[str], where: str) -> None:
    if not isinstance(table, dict):
        raise AliasError(f"{where}: expected a table")
    unknown = set(table) - allowed
    if unknown:
        raise AliasError(f"{where}: unknown key {sorted(unknown)[0]!r}")


def _strings(value: object, where: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise AliasError(f"{where}: expected a list of text")
    return list(value)


def _optional_string(value: object, where: str) -> str | None:
    if value is not None and not isinstance(value, str):
        raise AliasError(f"{where}: expected text")
    return value


def _address(text: str, where: str) -> None:
    try:
        ipaddress.ip_address(text)
    except ValueError as err:
        raise AliasError(f"{where}: {err}") from err


@dataclass(frozen=True, slots=True)
class Identity:
    key: str  # stable identity in the twin
    label: str  # what people read
    kind: str | None
    warning: str | None = None


def identify(
    aliases: Aliases, address: str, names: tuple[str, ...] = (), *, probed: bool = False
) -> Identity:
    """Which machine is behind this address (and these names)? See Aliases.machine_for."""
    alias = aliases.machine_for(address, names, probed=probed)
    network = aliases.network_for(address)
    kind = network.kind if network else None
    if alias is not None:
        others = [
            m.name for m in aliases.machines if m is not alias and any(n in m.names for n in names)
        ]
        warning = (
            f"{address} answers for names of other machines too ({', '.join(others)}); "
            "kept apart as the alias file says"
            if others
            else None
        )
        return Identity(f"alias:{alias.name}", alias.name, alias.kind or kind, warning)
    if address in aliases.shared:
        if names:
            name = sorted(names)[0]
            return Identity(f"name:{name}", f"{name} (name only)", kind)
        return Identity(f"shared:{address}", f"{address} (shared)", kind)
    try:
        ipaddress.ip_address(address)
    except ValueError:  # a listed name that never resolved
        return Identity(f"name:{address}", f"{address} (name only)", kind)
    claimed = sorted({m.name for m in aliases.machines if any(n in m.names for n in names)})
    warning = (
        f"{address} was asked for a name of {', '.join(claimed)}, but it is not one of its "
        "addresses; kept apart (a probe of that name would settle it)"
        if claimed
        else None
    )
    return Identity(f"ip:{address}", sorted(names)[0] if names else address, kind, warning)


def profile_for(aliases: Aliases, client: str | None, server: str) -> str:
    """The link profile: a link is as exposed as its most exposed end (unknown if not said)."""
    if client is None:
        return "unknown"
    ends = [aliases.network_for(a) for a in (client, server)]
    said = [n.profile for n in ends if n is not None and n.profile and n.profile != "unknown"]
    return max(said, key=PROFILES.index) if said else "unknown"


# ---------------------------------------------------------------- forgetting


def active(last_seen: datetime | None, now: datetime, forget_after: timedelta) -> bool:
    return last_seen is not None and now - forget_after < last_seen <= now


def window(now: datetime, forget_after: timedelta) -> tuple[datetime, datetime]:
    """Sightings in (start, end] count on the day `now`."""
    return now - forget_after, now


def combine(states: list[str]) -> str:
    """Any classical answer makes it classical; pq only if every answer is pq."""
    if CLASSICAL in states:
        return CLASSICAL
    if states and all(s == PQ for s in states):
        return PQ
    return UNKNOWN


# ---------------------------------------------------------------- differences


@dataclass(frozen=True, slots=True)
class ServiceView:
    """A service as it stood on one day."""

    machine: str  # machine label
    machine_key: str
    port: int
    transport: str
    protocol: str
    state: str
    versions: tuple[str, ...]
    groups: tuple[str, ...]
    certificate: str | None  # signature algorithm of the leaf, if probed
    reasons: tuple[str, ...] = ()  # why it has its state: server, client, old_protocol...
    profiles: tuple[str, ...] = ()  # link profiles of its active clients

    @property
    def name(self) -> str:
        return f"{self.machine} {self.protocol.upper()} {self.port}/{self.transport}"


def service_id(key: tuple[str, int, str, str]) -> str:
    """A service's stable id: machine key, port, transport and protocol."""
    machine, port, transport, protocol = key
    return f"{machine}|{port}/{transport}/{protocol}"


@dataclass(frozen=True, slots=True)
class Snapshot:
    at: datetime
    machines: dict[str, str]  # key -> label, active ones only
    services: dict[tuple[str, int, str, str], ServiceView]  # active ones only
    links: set[tuple[str, tuple[str, int, str, str]]]  # (client key, service key)
    profiles: dict[tuple[str, tuple[str, int, str, str]], str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True, order=True)
class Change:
    kind: str
    subject: str
    before: str | None = None
    after: str | None = None

    def describe(self) -> str:
        if self.before is None and self.after is None:
            return f"{self.kind.replace('_', ' ')}: {self.subject}"
        return f"{self.kind.replace('_', ' ')}: {self.subject}: {self.before} -> {self.after}"


def differences(old: Snapshot, new: Snapshot) -> list[Change]:
    changes: list[Change] = []
    for key in new.machines.keys() - old.machines.keys():
        changes.append(Change("machine_appeared", new.machines[key]))
    for key in old.machines.keys() - new.machines.keys():
        changes.append(Change("machine_gone", old.machines[key]))
    for service in new.services.keys() - old.services.keys():
        changes.append(Change("service_appeared", new.services[service].name))
    for service in old.services.keys() - new.services.keys():
        changes.append(Change("service_gone", old.services[service].name))
    for service in new.services.keys() & old.services.keys():
        a, b = old.services[service], new.services[service]
        for kind, before, after in (
            ("state_changed", a.state, b.state),
            ("version_changed", ", ".join(a.versions), ", ".join(b.versions)),
            ("group_changed", ", ".join(a.groups), ", ".join(b.groups)),
            ("certificate_changed", a.certificate, b.certificate),
        ):
            if before != after and (kind != "certificate_changed" or (before and after)):
                changes.append(Change(kind, b.name, before or "-", after or "-"))
    labels = {**old.machines, **new.machines}
    services = {**old.services, **new.services}
    for client, service in new.links - old.links:
        changes.append(Change("link_appeared", f"{labels[client]} -> {services[service].name}"))
    for client, service in old.links - new.links:
        changes.append(Change("link_gone", f"{labels[client]} -> {services[service].name}"))
    return sorted(changes)
