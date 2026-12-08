"""Satellite links of the twin, as a report for the command line, the API and the web.

For every network of the alias file that says where it is:
- with `orbits` (a low-orbit constellation): the day hour by hour, today and
  after the change, and the cheapest remedy;
- with `geo_longitude`: the distance to the geostationary satellite and the
  round trip that distance alone sets.
"""

from dataclasses import asdict
from datetime import date
from pathlib import Path

from twinlock.adapters import orbit_files
from twinlock.core import orbits, satellite
from twinlock.core.links import Links, Value
from twinlock.core.simulate import Change
from twinlock.core.twin import Aliases, Network

# A low-orbit link of a kind the user did not say is narrowband, like Orbcomm.
DEFAULT_LOW_ORBIT_PROFILE = "iot_satellite"


def _profile(network: Network, links: Links) -> str:
    """The constellation's own link profile if there is one, else the network's."""
    if network.place and network.place.orbits in links.profiles:
        return str(network.place.orbits)
    name = network.profile or DEFAULT_LOW_ORBIT_PROFILE
    return name if name in links.profiles else DEFAULT_LOW_ORBIT_PROFILE


def network_report(
    network: Network,
    links: Links,
    change: Change,
    day: date,
    elements: Path | None = None,
) -> dict[str, object] | None:
    place = network.place
    if place is None or (place.orbits is None and place.geo_longitude is None):
        return None
    site = orbits.Site(place.latitude, place.longitude)
    out: dict[str, object] = {
        "network": network.name,
        "cidr": str(network.cidr),
        "kind": network.kind,
        "latitude": place.latitude,
        "longitude": place.longitude,
        "timezone": place.timezone,
        "day": day.isoformat(),
        "change": change.name,
    }
    if place.geo_longitude is not None:
        look = orbits.geostationary(site, place.geo_longitude)
        out["geo"] = {
            "satellite_longitude": place.geo_longitude,
            "range_km": round(look.range_km, 1),
            "elevation_deg": round(look.elevation_deg, 1),
            "visible": look.elevation_deg > 0,
            "round_trip_ms": {
                "value": round(look.round_trip_ms, 1),
                "origin": "modelled",
                "source": "distance to the satellite, up and down twice at the speed of light",
            },
        }
    if place.orbits is not None:
        stored = orbit_files.load(elements) if elements else orbit_files.bundled(place.orbits)
        profile = links.profiles[_profile(network, links)]
        fresh = satellite.freshness(stored, day)
        timeout = (
            Value(place.timeout_s, "assumed", "declared in the alias file")
            if place.timeout_s is not None
            else links.timeout(network.kind)
        )
        hours = satellite.hours(stored, site, profile, change, links, kind=network.kind,
                                day=day, timezone=place.timezone, timeout=timeout)  # fmt: skip
        found = satellite.remedies(stored, site, profile, change, links, kind=network.kind,
                                   day=day, timezone=place.timezone, timeout=timeout)  # fmt: skip
        best = satellite.recommend(found)
        needed = any(h.result in {"breaks", "partial"} for h in hours)
        out["low_orbit"] = {
            "constellation": place.orbits,
            "profile": profile.name,
            "satellites": len(stored.satellites),
            "elements": {
                "source": stored.source,
                "epoch": fresh.epoch.isoformat(timespec="minutes"),
                "age_days": fresh.age_days,
                "stale": fresh.stale,
            },
            "processing_ms": asdict(satellite.PROCESSING_MS),
            "min_elevation_deg": satellite.MIN_ELEVATION,
            "timeout_s": asdict(timeout),
            "hours": [asdict(h) for h in hours],
            "remedies": [
                {k: v for k, v in asdict(r).items() if k != "hours"}
                | {"after": [h.after for h in r.hours]}
                for r in found
            ],
            "remedy_needed": needed,
            "recommended": best.name if (best and needed) else None,
        }
    return out


def report(
    aliases: Aliases,
    links: Links,
    change: Change,
    day: date,
    elements: Path | None = None,
) -> list[dict[str, object]]:
    out = []
    for network in aliases.networks:
        r = network_report(network, links, change, day, elements)
        if r is not None:
            out.append(r)
    return out
