"""A cash machine on a low-orbit satellite link: which hours a change works,
which it does not, and the cheapest remedy."""

from datetime import date
from pathlib import Path

import pytest

from twinlock.adapters import orbit_files
from twinlock.core import orbits, satellite
from twinlock.core.links import default_links
from twinlock.core.simulate import PRESETS, TODAY, Change, flights

ORBITS = Path(__file__).resolve().parents[2] / "src" / "twinlock" / "data" / "orbits"
LINKS = default_links()
MADRID = orbits.Site(40.4168, -3.7038, 0.667)
DAY = date(2026, 12, 8)


@pytest.fixture(scope="module")
def stored() -> orbits.Stored:
    return orbit_files.load(ORBITS / "orbcomm.tle")


def _hours(stored: orbits.Stored, change: Change) -> list[satellite.Hour]:
    return satellite.hours(
        stored, MADRID, LINKS.profiles["iot_satellite"], change, LINKS, kind="atm",
        day=DAY, timezone="Europe/Madrid",
    )  # fmt: skip


def test_a_day_has_hours_that_work_and_hours_that_do_not(stored: orbits.Stored) -> None:
    found = _hours(stored, PRESETS["hybrid-mldsa65"])
    assert len(found) == 24
    results = {h.result for h in found}
    assert "works" in results
    assert results & {"breaks", "partial", "no_link"}
    for h in found:
        assert h.why  # every hour says why
        assert 0 <= h.after <= h.today <= 1 or h.today == 0


def test_an_hour_with_no_satellite_fails_today_as_well(stored: orbits.Stored) -> None:
    for h in _hours(stored, PRESETS["hybrid"]):
        if h.passes == 0:
            assert h.result == "no_link"
            assert h.today == 0


def test_a_handshake_longer_than_the_terminal_waits_breaks_every_hour_with_a_satellite(
    stored: orbits.Stored,
) -> None:
    big = Change("x25519mlkem768", "ml-dsa-87", "full", True)
    for h in _hours(stored, big):
        assert h.result in {"breaks", "no_link"}
        if h.result == "breaks":
            assert h.cause == "timeout"


def test_the_cheapest_remedy_that_works_is_recommended(stored: orbits.Stored) -> None:
    big = Change("x25519mlkem768", "ml-dsa-87", "full", True)
    remedies = satellite.remedies(stored, MADRID, LINKS.profiles["iot_satellite"], big, LINKS,
                                  kind="atm", day=DAY, timezone="Europe/Madrid")  # fmt: skip
    names = [r.name for r in remedies]
    assert names == sorted(names, key=lambda n: satellite.REMEDY_COST[n])  # cheapest first
    best = satellite.recommend(remedies)
    assert best is not None
    assert best.works_hours >= max(r.works_hours for r in remedies if r.name == "short_chain")
    assert best.works_hours > 0
    for r in remedies:
        assert r.cost_origin == "assumed"


def test_resumption_sends_no_certificates() -> None:
    big = Change("x25519mlkem768", "ml-dsa-87", "full", True)
    resumed = Change("x25519mlkem768", "ml-dsa-87", "full", True, "resumption")
    assert flights(resumed).down < flights(TODAY).down + 1200  # only the ML-KEM ciphertext more
    assert flights(resumed).up < flights(big).up / 5


def test_compression_cannot_shrink_ml_dsa_keys_or_signatures() -> None:
    plain = Change("x25519mlkem768", "ml-dsa-65", "full")
    squeezed = Change("x25519mlkem768", "ml-dsa-65", "full", remedy="compression")
    saved = flights(plain).down - flights(squeezed).down
    assert 0 < saved < 3 * 260  # at most the non-key part of three certificates


def test_old_elements_are_flagged(stored: orbits.Stored) -> None:
    report = satellite.freshness(stored, date(2027, 3, 1))
    assert report.stale
    assert report.age_days > 80
    assert not satellite.freshness(stored, DAY).stale
