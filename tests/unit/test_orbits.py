"""Orbits. Expected values come from outside Twinlock: Vallado's official SGP4
test vectors, the Astronomical Almanac's sidereal time, and a hand calculation."""

import math
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import sgp4

from twinlock.adapters import orbit_files
from twinlock.core import orbits

EXAMPLES = Path(__file__).resolve().parents[2] / "src" / "twinlock" / "data" / "orbits"
VECTORS = Path(os.path.dirname(sgp4.__file__))


def _official_vectors() -> list[tuple[str, str, float, tuple[float, float, float]]]:
    """(line 1, line 2, minutes since epoch, TEME position km) from tcppver.out.

    SGP4-VER.TLE and tcppver.out are the verification files of Vallado, Crawford,
    Hujsak and Kelso, "Revisiting Spacetrack Report #3", AIAA 2006-6753.
    """
    tles: dict[str, tuple[str, str]] = {}
    lines = (VECTORS / "SGP4-VER.TLE").read_text().splitlines()
    for i, line in enumerate(lines):
        if line.startswith("1 ") and i + 1 < len(lines) and lines[i + 1].startswith("2 "):
            tles[str(int(line[2:7]))] = (line[:69], lines[i + 1][:69])
    out = []
    current: str | None = None
    for line in (VECTORS / "tcppver.out").read_text().splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] == "xx":
            current = parts[0]
            continue
        if current is None or current not in tles or len(parts) < 4:
            continue
        try:
            t, x, y, z = (float(p) for p in parts[:4])
        except ValueError:
            continue
        out.append((*tles[current], t, (x, y, z)))
    return out


def test_positions_match_the_official_sgp4_test_vectors() -> None:
    vectors = _official_vectors()
    assert len(vectors) > 500
    checked = 0
    for line1, line2, minutes, expected in vectors:
        sat = orbits.Satellite.from_tle("test", line1, line2)
        got = sat.teme(sat.epoch + timedelta(minutes=minutes))
        if got is None:  # the reference also stops at decayed satellites
            continue
        assert math.dist(got, expected) < 1e-3, f"{line1[2:7]} at {minutes} min"  # 1 m
        checked += 1
    assert checked > 500


def test_sidereal_time_at_j2000() -> None:
    # Astronomical Almanac: GMST = 18.697374558 h at 2000-01-01 12:00 UT1 (280.46061837°).
    when = datetime(2000, 1, 1, 12, tzinfo=UTC)
    assert math.degrees(orbits.gmst(when)) == pytest.approx(280.46061837, abs=1e-6)


def test_geostationary_delay_from_madrid_matches_the_hand_calculation() -> None:
    # By hand, WGS84 (a = 6378.137 km, f = 1/298.257223563), Madrid 40.4168 N,
    # 3.7038 W, 667 m; a geostationary satellite at 30 W, radius 42,164.17 km:
    #   N = a / sqrt(1 - e² sin² lat) = 6387.1299 km
    #   site = ((N+h) cos lat cos lon, (N+h) cos lat sin lon, (N(1-e²)+h) sin lat)
    #        = (4853.180, -314.164, 4113.763) km
    #   satellite = (42164.17 cos 30°, -42164.17 sin 30°, 0) = (36515.36, -21082.09, 0) km
    #   range = |satellite - site| = 38,088.26 km; elevation 36.04°
    #   one way = 38,088.26 / 299,792.458 = 127.05 ms
    #   round trip through the satellite and a gateway at the same distance = 4 x = 508.2 ms
    madrid = orbits.Site(40.4168, -3.7038, 0.667)
    geo = orbits.geostationary(madrid, -30.0)
    assert geo.range_km == pytest.approx(38088.26, abs=0.05)
    assert geo.elevation_deg == pytest.approx(36.04, abs=0.01)
    assert geo.one_way_ms == pytest.approx(127.05, abs=0.01)
    assert geo.round_trip_ms == pytest.approx(508.2, abs=0.1)


def test_a_satellite_below_the_horizon_is_not_visible() -> None:
    madrid = orbits.Site(40.4168, -3.7038, 0.667)
    # 120 E is on the other side of the Earth.
    assert orbits.geostationary(madrid, 120.0).elevation_deg < 0


def test_orbcomm_passes_over_madrid_come_and_go() -> None:
    stored = orbit_files.load(EXAMPLES / "orbcomm.tle")
    assert len(stored.satellites) >= 10
    madrid = orbits.Site(40.4168, -3.7038, 0.667)
    day = datetime(2026, 12, 8, tzinfo=UTC)
    passes = orbits.passes(
        stored.satellites, madrid, day, day + timedelta(days=1), min_elevation=10
    )
    assert passes, "no pass in a day"
    for p in passes:
        assert p.end > p.start
        assert 10 <= p.max_elevation <= 90
        # A low-orbit pass above 10 degrees lasts minutes, not hours.
        assert timedelta(seconds=30) < p.end - p.start < timedelta(minutes=20)
    covered = orbits.coverage(passes, day, day + timedelta(days=1))
    assert 0 < covered < 1, "Orbcomm leaves gaps over Madrid"
    for hour in range(24):  # a share of each hour, never outside 0..1
        start = day + timedelta(hours=hour)
        assert 0 <= orbits.coverage(passes, start, start + timedelta(hours=1)) <= 1


def test_stored_elements_say_how_old_they_are() -> None:
    stored = orbit_files.load(EXAMPLES / "orbcomm.tle")
    assert stored.oldest_epoch <= stored.newest_epoch
    later = stored.newest_epoch + timedelta(days=30)
    assert stored.age_days(later) >= 30
    assert stored.stale(later)
    assert not stored.stale(stored.newest_epoch + timedelta(days=1))


def test_an_element_set_with_an_impossible_epoch_is_a_clean_error() -> None:
    # Found by scripts/fuzz.py: a damaged epoch field put the date past year 9999.
    text = (
        "1 25982U 99065C   2630000622  00000+0  25353-3 0  9994\n"
        "2 25118  45.0144 296.2357 0002189 326.4402  70.5430 14.47931061519563\n"
    )
    with pytest.raises(orbits.OrbitsError):
        orbits.parse(text, "broken.tle")
