"""Which hosts Twinlock may contact: only the ones the user wrote down.

The rules here are the brakes of the active probes. No list, no probe; no
network larger than a /24 (IPv4) or a /120 (IPv6); no host that is not in the
list. Every refusal says why, in words a person can act on.
"""

import ipaddress
import tomllib
from dataclasses import dataclass

MAX_IPV4_PREFIX = 24  # a /24 is 256 addresses: a small office, not the internet
MAX_IPV6_PREFIX = 120
MAX_PORTS = 16
DEFAULT_PORTS = (443,)


class TargetError(ValueError):
    """The targets file asks for something Twinlock will not do."""


@dataclass(frozen=True, slots=True)
class Target:
    """One line of the user's list: a host name or address, or a small network."""

    name: str  # as the user wrote it
    ports: tuple[int, ...]
    network: bool = False


@dataclass(frozen=True, slots=True)
class Endpoint:
    """One address and port to contact, and the name to send as SNI (if any)."""

    host: str  # host name or IP address
    port: int
    sni: str | None


def parse_targets(text: str) -> list[Target]:
    """Read a targets file (TOML) and refuse anything outside the brakes."""
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError as err:
        raise TargetError(f"the targets file is not valid TOML: {err}") from err
    unknown = set(doc) - {"target"}
    if unknown:
        raise TargetError(f"unknown section(s) {sorted(unknown)}: only [[target]] is allowed")
    entries = doc.get("target", [])
    if not isinstance(entries, list) or not entries:
        raise TargetError(
            "the targets file lists no [[target]]: Twinlock only contacts hosts you list"
        )
    return [_target(entry, n) for n, entry in enumerate(entries, start=1)]


def _target(entry: object, n: int) -> Target:
    where = f"target {n}"
    if not isinstance(entry, dict):
        raise TargetError(f"{where}: expected a table with host or network")
    extra = set(entry) - {"host", "network", "ports"}
    if extra:
        raise TargetError(f"{where}: unknown key(s) {sorted(extra)}")
    ports = _ports(entry.get("ports", list(DEFAULT_PORTS)), where)
    if ("host" in entry) == ("network" in entry):
        raise TargetError(f"{where}: give either host or network, not both or neither")
    if "network" in entry:
        return Target(_network(entry["network"], where), ports, network=True)
    return Target(_host(entry["host"], where), ports)


def _ports(value: object, where: str) -> tuple[int, ...]:
    if not isinstance(value, list) or not value:
        raise TargetError(f"{where}: ports must be a non-empty list, such as [443]")
    if len(value) > MAX_PORTS:
        raise TargetError(f"{where}: at most {MAX_PORTS} ports per target")
    for port in value:
        if not isinstance(port, int) or isinstance(port, bool) or not 0 < port < 65536:
            raise TargetError(f"{where}: {port!r} is not a port number")
    return tuple(dict.fromkeys(value))


def _network(value: object, where: str) -> str:
    if not isinstance(value, str):
        raise TargetError(f'{where}: network must be text, such as "192.0.2.0/28"')
    try:
        net = ipaddress.ip_network(value, strict=True)
    except ValueError as err:
        raise TargetError(f"{where}: {value!r} is not a network ({err})") from err
    limit = MAX_IPV4_PREFIX if net.version == 4 else MAX_IPV6_PREFIX
    if net.prefixlen < limit:
        raise TargetError(
            f"{where}: {value} has {net.num_addresses:,} addresses; the largest network "
            f"Twinlock probes is a /{limit}. Split it, and list only what you own."
        )
    return str(net)


def _host(value: object, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise TargetError(f"{where}: host must be a name or an address")
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        pass
    name = value.lower().rstrip(".")
    labels = name.split(".")
    if len(name) > 253 or not all(_label_ok(label) for label in labels):
        raise TargetError(f"{where}: {value!r} is not a host name (no wildcards or spaces)")
    return name


def _label_ok(label: str) -> bool:
    return (
        0 < len(label) <= 63
        and all(ch.isascii() and (ch.isalnum() or ch == "-") for ch in label)
        and not label.startswith("-")
        and not label.endswith("-")
    )


def endpoints(targets: list[Target], only: str | None = None) -> list[Endpoint]:
    """Every address and port the list allows, optionally narrowed to one listed host."""
    if only is not None:
        targets = _only(targets, only)
    out: list[Endpoint] = []
    for t in targets:
        if t.network:
            net = ipaddress.ip_network(t.name)
            hosts = [str(a) for a in net.hosts()] or [str(net.network_address)]
            out += [Endpoint(h, p, None) for h in hosts for p in t.ports]
        else:
            sni = None if _is_address(t.name) else t.name
            out += [Endpoint(t.name, p, sni) for p in t.ports]
    return list(dict.fromkeys(out))


def _only(targets: list[Target], only: str) -> list[Target]:
    wanted = only.lower().rstrip(".")
    try:
        address = ipaddress.ip_address(wanted)
    except ValueError:
        address = None
    picked = []
    for t in targets:
        if not t.network and t.name == (str(address) if address else wanted):
            picked.append(t)
        elif t.network and address is not None and address in ipaddress.ip_network(t.name):
            picked.append(Target(str(address), t.ports))
    if not picked:
        raise TargetError(
            f"{only!r} is not in the targets file: Twinlock only contacts hosts you list. "
            "Add it to the file if you own it or have written permission to test it."
        )
    return picked


def _is_address(name: str) -> bool:
    try:
        ipaddress.ip_address(name)
    except ValueError:
        return False
    return True
