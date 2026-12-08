"""Quantum risk and quantum key distribution. Expected values come from the
papers cited, never from Twinlock itself."""

import itertools

import pytest

from twinlock.core import quantum

GYS = quantum.FIBRE_SYSTEMS["gys"]


def test_optimal_mean_photon_number_matches_ma_qi_zhao_lo() -> None:
    # Ma, Qi, Zhao, Lo, Phys. Rev. A 72, 012326 (2005), after eq. 12:
    # "µ optimal ≈ 0.54 for f(e) = 1 and µ optimal ≈ 0.48 for f(e) = 1.22" (GYS).
    assert quantum.optimal_mu(GYS.error_detector.value, 1.0) == pytest.approx(0.54, abs=0.01)
    assert quantum.optimal_mu(GYS.error_detector.value, 1.22) == pytest.approx(0.48, abs=0.01)


def test_decoy_bb84_reaches_the_published_maximum_distance() -> None:
    # Same paper, figure 2: infinite decoy states with the GYS parameters
    # (table 1) give "a maximal secure distance of 142.05km".
    assert quantum.max_distance_km(GYS, mu=0.48) == pytest.approx(142.05, abs=0.5)


def test_key_rate_falls_with_distance_and_is_zero_beyond_the_maximum() -> None:
    rates = [quantum.key_rate(GYS, km, mu=0.48) for km in range(0, 150, 10)]
    assert all(a > b for a, b in itertools.pairwise(rates) if b > 0)
    assert quantum.key_rate(GYS, 145, mu=0.48) == 0
    # About an order of magnitude every 50 km (0.21 dB/km), as in figure 2.
    assert 5 < rates[0] / rates[5] < 20


def test_rate_in_bits_per_second_says_where_its_numbers_come_from() -> None:
    link = quantum.fibre_link("a", "b", 20.0, GYS)
    assert link.bits_per_second.origin == "modelled"
    assert link.bits_per_second.value == pytest.approx(
        quantum.key_rate(GYS, 20.0) * GYS.pulse_rate_hz.value
    )
    too_far = quantum.fibre_link("a", "c", 160.0, GYS)
    assert too_far.bits_per_second.value == 0
    assert too_far.note  # says a trusted node is needed


def test_satellite_key_per_pass_matches_micius() -> None:
    # Liao et al., Nature 549, 43 (2017): 273 s of data, "secure final key of
    # 300,939 bits ... a key rate of ~1.1 kbit/s".
    assert quantum.satellite_key_bits(273) == pytest.approx(300_939, rel=0.01)


def test_mosca_flags_data_that_must_stay_secret_past_the_quantum_computer() -> None:
    scenarios = quantum.default_scenarios(2026)
    assert all(s.years.origin == "assumed" and s.source for s in scenarios)
    # x + y > z: 10 years of secrecy plus 5 of migration against a computer in 10.
    risk = quantum.mosca("customer records", shelf_years=10, migration_years=5, scenarios=scenarios)
    by_name = {r.scenario: r for r in risk}
    assert by_name["gri-2025-10y"].at_risk
    assert by_name["gri-2025-10y"].years_exposed == 5
    short = quantum.mosca("card authorisations", shelf_years=0.1, migration_years=2,
                          scenarios=scenarios)  # fmt: skip
    assert not any(r.at_risk for r in short if r.scenario != "mosca-2015")


def test_mosca_rejects_negative_years() -> None:
    with pytest.raises(ValueError, match="negative"):
        quantum.mosca("x", shelf_years=-1, migration_years=1, scenarios=[])


def test_the_example_files_parse() -> None:
    from pathlib import Path

    examples = Path(__file__).resolve().parents[2] / "examples"
    plan = quantum.parse_risk((examples / "quantum.toml").read_text())
    assert {r.data for r in plan.risks if r.at_risk} >= {"mortgage contracts", "health data"}
    system, links = quantum.parse_network((examples / "qkd-metro.toml").read_text())
    assert system is GYS
    assert any(link.bits_per_second.value == 0 for link in links)  # one hop too far
    assert any(link.kind == "satellite" for link in links)


@pytest.mark.parametrize(
    "text",
    [
        "year = 2026\nmigration_years = -1\n[[data]]\nname='x'\nsecrecy_years=1",
        "year = 2026\nmigration_years = 1\n[[data]]\nname=''\nsecrecy_years=1",
        "year = 2026\nmigration_years = 1",
        "year = 2026\nmigration_years = 1\ndata = 3",
        "not toml",
    ],
)
def test_bad_risk_files_are_refused(text: str) -> None:
    with pytest.raises(quantum.QuantumError):
        quantum.parse_risk(text)
