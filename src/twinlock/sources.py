"""Load every source the user gives (captures and probe files): into one inventory,
or as dated sightings for the twin."""

from datetime import UTC, datetime
from pathlib import Path

from twinlock.adapters.capture.files import CaptureError
from twinlock.adapters.probe.output import ProbeFileError, from_json, probe_time
from twinlock.core.inventory import Inventory
from twinlock.core.probe import ProbeResult
from twinlock.core.twin import CertificateFact, Sighting
from twinlock.core.verdict import Result
from twinlock.scan import scan


class SourceError(ValueError):
    pass


def load(paths: list[Path]) -> Inventory:
    inventory = Inventory()
    for path in paths:
        try:
            if path.suffix.lower() == ".json":
                inventory.add_probe(path.name, from_json(path.read_text(encoding="utf-8")))
            else:
                inventory.add_scan(path.name, scan(path).results)
        except (OSError, CaptureError, ProbeFileError, UnicodeDecodeError) as err:
            raise SourceError(f"{path}: {err}") from err
    return inventory


def sightings(paths: list[Path], at: datetime | None = None) -> list[Sighting]:
    """Every handshake and probe answer in the sources, with the moment it was seen.

    Captures carry their own times. A probe file carries the time it was
    written; an older one without it needs `at`.
    """
    out: list[Sighting] = []
    for path in paths:
        try:
            if path.suffix.lower() == ".json":
                text = path.read_text(encoding="utf-8")
                when = probe_time(text) or at
                if when is None:
                    raise SourceError(f"{path}: this probe file has no date; give one with --at")
                out += [_from_probe(path.name, when, p) for p in from_json(text)]
            else:
                results = scan(path).results
                try:
                    out += [_from_scan(path.name, r) for r in results]
                except (ValueError, OverflowError) as err:  # a time no date can hold
                    raise SourceError(f"{path}: a packet has an impossible time ({err})") from err
        except (OSError, CaptureError, ProbeFileError, UnicodeDecodeError) as err:
            raise SourceError(f"{path}: {err}") from err
    return out


def _from_scan(source: str, r: Result) -> Sighting:
    return Sighting(
        at=datetime.fromtimestamp(r.first_seen, UTC),
        source=source,
        server=r.server,
        port=r.port,
        transport="udp" if r.protocol == "quic" else "tcp",
        protocol=r.protocol,
        client=r.client,
        names=(r.sni,) if r.sni and not r.ech else (),  # an ECH name is a cover
        state=r.state,
        reason=r.reason,
        group=r.group,
        version=r.version,
    )


def _from_probe(source: str, at: datetime, p: ProbeResult) -> Sighting:
    leaf = p.certificates[0] if p.certificates else None
    version = "TLS 1.3" if p.tls13 else "TLS 1.2" if p.tls12 else None
    return Sighting(
        at=at,
        source=source,
        server=p.address or p.host,
        port=p.port,
        transport="tcp",
        protocol="tls",
        client=None,
        names=tuple(sorted({n for n in (p.sni, p.host) if n and n != p.address})),
        state=p.state,
        reason=p.reason,
        group=p.group,
        version=version,
        certificate=CertificateFact(
            leaf.subject,
            leaf.signature_algorithm,
            leaf.key_algorithm,
            leaf.key_size,
            leaf.not_after,
            p.certificate_state,
        )
        if leaf
        else None,
    )
