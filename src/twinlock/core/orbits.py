"""Where satellites are, seen from a site on the ground.

- Low orbits: public orbital elements (two-line element sets, as CelesTrak
  publishes them) propagated with SGP4, Vallado's reference implementation
  (the `sgp4` package). Positions come out in the TEME frame and are turned
  to Earth-fixed coordinates with the Greenwich mean sidereal time (IAU 1982,
  as Vallado does); polar motion is ignored (a few metres).
- Geostationary: a satellite fixed over the equator at a given longitude.

Distances are in kilometres, angles in degrees unless a name says radians.
Elements age: SGP4 drifts by about a kilometre a day, so every stored set
says when it was made and the caller is told when it is old.
"""

import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sgp4.api import WGS72, Satrec, jday

LIGHT_KM_S = 299_792.458
WGS84_A = 6378.137
WGS84_F = 1 / 298.257223563
GEO_RADIUS_KM = 42_164.17  # from the centre of the Earth
STALE_AFTER_DAYS = 14


@dataclass(frozen=True, slots=True)
class Site:
    latitude: float
    longitude: float
    altitude_km: float = 0.0

    def ecef(self) -> tuple[float, float, float]:
        """Earth-fixed position on the WGS84 ellipsoid."""
        lat, lon = math.radians(self.latitude), math.radians(self.longitude)
        e2 = WGS84_F * (2 - WGS84_F)
        n = WGS84_A / math.sqrt(1 - e2 * math.sin(lat) ** 2)
        h = self.altitude_km
        return (
            (n + h) * math.cos(lat) * math.cos(lon),
            (n + h) * math.cos(lat) * math.sin(lon),
            (n * (1 - e2) + h) * math.sin(lat),
        )

    def up(self) -> tuple[float, float, float]:
        lat, lon = math.radians(self.latitude), math.radians(self.longitude)
        return (math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat))


@dataclass(frozen=True, slots=True)
class Look:
    """A satellite seen from a site: how far and how high above the horizon."""

    range_km: float
    elevation_deg: float

    @property
    def one_way_ms(self) -> float:
        return self.range_km / LIGHT_KM_S * 1000

    @property
    def round_trip_ms(self) -> float:
        """Up to the satellite and down to a gateway as far away, and back (bent pipe)."""
        return 4 * self.one_way_ms


def look(site: Site, target: tuple[float, float, float]) -> Look:
    here = site.ecef()
    v = tuple(t - h for t, h in zip(target, here, strict=True))
    distance = math.sqrt(sum(c * c for c in v))
    sine = sum(a * b for a, b in zip(site.up(), v, strict=True)) / distance
    return Look(distance, math.degrees(math.asin(max(-1.0, min(1.0, sine)))))


def geostationary(site: Site, longitude: float) -> Look:
    lon = math.radians(longitude)
    return look(site, (GEO_RADIUS_KM * math.cos(lon), GEO_RADIUS_KM * math.sin(lon), 0.0))


def gmst(when: datetime) -> float:
    """Greenwich mean sidereal time in radians (IAU 1982; UT1 taken as UTC)."""
    t = (_julian(when) - 2451545.0) / 36525
    seconds = 67310.54841 + (876600 * 3600 + 8640184.812866) * t + 0.093104 * t**2 - 6.2e-6 * t**3
    return math.radians((seconds % 86400) / 240)


def _julian(when: datetime) -> float:
    w = when.astimezone(UTC)
    jd, fr = jday(w.year, w.month, w.day, w.hour, w.minute, w.second + w.microsecond / 1e6)
    return float(jd + fr)


@dataclass(frozen=True)
class Satellite:
    name: str
    record: Satrec
    epoch: datetime

    @classmethod
    def from_tle(cls, name: str, line1: str, line2: str) -> "Satellite":
        record = Satrec.twoline2rv(line1, line2, WGS72)
        epoch = datetime(2000, 1, 1, 12, tzinfo=UTC) + timedelta(
            days=record.jdsatepoch + record.jdsatepochF - 2451545.0
        )
        return cls(name, record, epoch)

    def teme(self, when: datetime) -> tuple[float, float, float] | None:
        """Position in the TEME frame (km); None where SGP4 reports an error (decay)."""
        minutes = (when - self.epoch).total_seconds() / 60
        error, r, _ = self.record.sgp4_tsince(minutes)
        if error != 0:
            return None
        return (float(r[0]), float(r[1]), float(r[2]))

    def ecef(self, when: datetime) -> tuple[float, float, float] | None:
        r = self.teme(when)
        if r is None:
            return None
        theta = gmst(when)
        c, s = math.cos(theta), math.sin(theta)
        return (c * r[0] + s * r[1], -s * r[0] + c * r[1], r[2])


@dataclass(frozen=True)
class Stored:
    """Elements read from a file, and how old they are."""

    satellites: list[Satellite]
    source: str

    @property
    def oldest_epoch(self) -> datetime:
        return min(s.epoch for s in self.satellites)

    @property
    def newest_epoch(self) -> datetime:
        return max(s.epoch for s in self.satellites)

    def age_days(self, at: datetime) -> float:
        return (at - self.oldest_epoch).total_seconds() / 86400

    def stale(self, at: datetime) -> bool:
        return abs(self.age_days(at)) > STALE_AFTER_DAYS


class OrbitsError(ValueError):
    pass


def parse(text: str, source: str = "") -> Stored:
    """Two- or three-line element sets (name line optional)."""
    lines = [line.rstrip() for line in text.splitlines() if line.strip()]
    satellites = []
    name = ""
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("1 ") and i + 1 < len(lines) and lines[i + 1].startswith("2 "):
            try:
                satellites.append(Satellite.from_tle(name or line[2:7].strip(), line, lines[i + 1]))
            except (ValueError, IndexError, OverflowError) as err:
                raise OrbitsError(f"{source}: bad element set near {name!r}: {err}") from None
            name = ""
            i += 2
            continue
        name = line.strip()
        i += 1
    if not satellites:
        raise OrbitsError(f"{source}: no element sets found")
    return Stored(satellites, source)


@dataclass(frozen=True, slots=True)
class Pass:
    satellite: str
    start: datetime
    end: datetime
    max_elevation: float


def passes(
    satellites: list[Satellite],
    site: Site,
    start: datetime,
    end: datetime,
    *,
    min_elevation: float = 10.0,
    step: timedelta = timedelta(seconds=20),
) -> list[Pass]:
    """When each satellite is above `min_elevation` degrees, in time order."""
    out: list[Pass] = []
    for sat in satellites:
        rise: datetime | None = None
        best = -90.0
        t = start
        while t <= end:
            p = sat.ecef(t)
            el = look(site, p).elevation_deg if p is not None else -90.0
            if el >= min_elevation:
                if rise is None:
                    rise, best = t, el
                best = max(best, el)
            elif rise is not None:
                out.append(Pass(sat.name, rise, t, best))
                rise = None
            t += step
        if rise is not None:
            out.append(Pass(sat.name, rise, end, best))
    return sorted(out, key=lambda p: (p.start, p.satellite))


def coverage(found: list[Pass], start: datetime, end: datetime) -> float:
    """The share of [start, end] with at least one satellite in view."""
    clipped = ((max(p.start, start), min(p.end, end)) for p in found)
    spans = sorted((a, b) for a, b in clipped if a < b)
    covered = timedelta()
    current: tuple[datetime, datetime] | None = None
    for a, b in spans:
        if current and a <= current[1]:
            current = (current[0], max(current[1], b))
        else:
            if current:
                covered += current[1] - current[0]
            current = (a, b)
    if current:
        covered += current[1] - current[0]
    return covered / (end - start)
