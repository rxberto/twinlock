"""Quantum risk and quantum key distribution, kept apart from the rest.

Two different things live here, and they must not be confused:

- Mosca's inequality (M. Mosca, "Cybersecurity in an era with quantum
  computers: will we be ready?", IACR ePrint 2015/1075): data that must stay
  secret for x years, in a system that takes y years to migrate, is at risk
  if x + y is greater than z, the years until a quantum computer can break
  today's public-key cryptography. Twinlock does not predict z. It shows
  scenarios, each with its source, and the user sets x and y.
- Quantum key distribution (QKD) as a kind of link: how much key a link can
  make over fibre or from a satellite. The fibre model is decoy-state BB84 as
  in X. Ma, B. Qi, Y. Zhao, H.-K. Lo, "Practical decoy state for quantum key
  distribution", Phys. Rev. A 72, 012326 (2005), eq. 1 and 5-11, with the
  "infinite decoy" bound (the single-photon yield and error known exactly).
  The satellite figure is the one Micius measured.
"""

import math
import tomllib
from dataclasses import dataclass

from twinlock.core.links import Value

# ------------------------------------------------------------------ QKD over fibre


@dataclass(frozen=True, slots=True)
class FibreSystem:
    """A QKD system: Ma et al., table 1."""

    name: str
    loss_db_per_km: Value
    error_detector: Value  # chance a photon hits the wrong detector
    dark_count: Value  # Y0, background yield per pulse
    bob_efficiency: Value  # eta_Bob: Bob's optics and detectors
    pulse_rate_hz: Value
    error_correction: Value  # f(e): how far error correction is from the Shannon limit
    sifting: Value  # q: share of pulses with matching bases (1/2 in BB84)


_MA = "Ma, Qi, Zhao, Lo, Phys. Rev. A 72, 012326 (2005)"
FIBRE_SYSTEMS = {
    "gys": FibreSystem(
        "GYS (Gobby, Yuan, Shields 2004), 1550 nm",
        Value(0.21, "measured", f"{_MA}, table 1"),
        Value(0.033, "measured", f"{_MA}, table 1"),
        Value(1.7e-6, "measured", f"{_MA}, table 1"),
        Value(0.045, "measured", f"{_MA}, table 1"),
        Value(2e6, "measured", f"{_MA}, table 1"),
        Value(1.22, "assumed", f"{_MA}, section II"),
        Value(0.5, "modelled", "BB84: half the bases match"),
    ),
    "kth": FibreSystem(
        "KTH (Bourennane et al.), 1550 nm",
        Value(0.2, "measured", f"{_MA}, table 1"),
        Value(0.01, "measured", f"{_MA}, table 1"),
        Value(4e-4, "measured", f"{_MA}, table 1"),
        Value(0.143, "measured", f"{_MA}, table 1"),
        Value(1e5, "measured", f"{_MA}, table 1"),
        Value(1.22, "assumed", f"{_MA}, section II"),
        Value(0.5, "modelled", "BB84: half the bases match"),
    ),
}


def _h2(x: float) -> float:
    if x <= 0 or x >= 1:
        return 0.0
    return -x * math.log2(x) - (1 - x) * math.log2(1 - x)


def optimal_mu(error_detector: float, f: float) -> float:
    """Ma et al., eq. 12: (1 - mu) e^-mu = f H2(e_d) / (1 - H2(e_d))."""
    target = f * _h2(error_detector) / (1 - _h2(error_detector))
    low, high = 0.0, 1.0  # the left side falls from 1 to 0 on [0, 1]
    for _ in range(60):
        mid = (low + high) / 2
        if (1 - mid) * math.exp(-mid) > target:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def key_rate(system: FibreSystem, km: float, mu: float | None = None) -> float:
    """Secret key bits per pulse sent, never below zero (Ma et al., eq. 1)."""
    e_d, y0 = system.error_detector.value, system.dark_count.value
    f, q = system.error_correction.value, system.sifting.value
    if mu is None:
        mu = optimal_mu(e_d, f)
    eta = 10 ** (-system.loss_db_per_km.value * km / 10) * system.bob_efficiency.value
    gain = y0 + 1 - math.exp(-eta * mu)  # eq. 10
    error = (0.5 * y0 + e_d * (1 - math.exp(-eta * mu))) / gain  # eq. 11
    y1 = y0 + eta  # eq. 6 with i = 1
    q1 = y1 * mu * math.exp(-mu)
    e1 = (0.5 * y0 + e_d * eta) / y1
    rate = q * (-gain * f * _h2(error) + q1 * (1 - _h2(e1)))
    return max(rate, 0.0)


def max_distance_km(system: FibreSystem, mu: float | None = None) -> float:
    low, high = 0.0, 500.0
    for _ in range(60):
        mid = (low + high) / 2
        if key_rate(system, mid, mu) > 0:
            low = mid
        else:
            high = mid
    return low


@dataclass(frozen=True, slots=True)
class QkdLink:
    a: str
    b: str
    kind: str  # fibre or satellite
    km: float
    bits_per_second: Value
    note: str


def fibre_link(a: str, b: str, km: float, system: FibreSystem) -> QkdLink:
    rate = key_rate(system, km) * system.pulse_rate_hz.value
    note = ""
    if rate == 0:
        note = (
            f"No key beyond {max_distance_km(system):.0f} km with this system: the link needs a "
            "trusted node in between, which must be protected like a key store."
        )
    return QkdLink(a, b, "fibre", km, Value(rate, "modelled", f"{_MA}, eq. 1, {system.name}"), note)


# --------------------------------------------------------------- QKD from orbit

_LIAO = "Liao et al., Nature 549, 43 (2017), Micius satellite, 645-1200 km"
SATELLITE_KEY_RATE = Value(300_939 / 273, "measured", f"{_LIAO}: 300,939 bits in 273 s")


def satellite_key_bits(pass_seconds: float) -> float:
    """Final key from one night-time pass of a Micius-like satellite."""
    return SATELLITE_KEY_RATE.value * pass_seconds


# ----------------------------------------------------------------------- Mosca


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    years: Value  # z: years from now until a cryptographically relevant quantum computer
    source: str


def default_scenarios(this_year: int) -> list[Scenario]:
    """Three views from published sources. None is a prediction by Twinlock."""
    return [
        Scenario(
            "mosca-2015",
            Value(max(2031 - this_year, 0), "assumed", "Mosca 2015: a 1/2 chance by 2031"),
            'M. Mosca, IACR ePrint 2015/1075: "a 1/2 chance of breaking RSA-2048 by 2031"',
        ),
        Scenario(
            "gri-2025-10y",
            Value(10, "assumed", "experts: quite possible within 10 years"),
            'Global Risk Institute, Quantum Threat Timeline Report 2025: "quite possible '
            '(28-49%) within the next 10 years"',
        ),
        Scenario(
            "gri-2025-15y",
            Value(15, "assumed", "experts: likely within 15 years"),
            'Global Risk Institute, Quantum Threat Timeline Report 2025: "likely (51-70%) in '
            'the next 15"',
        ),
    ]


@dataclass(frozen=True, slots=True)
class Risk:
    data: str
    scenario: str
    shelf_years: float  # x, set by the user
    migration_years: float  # y, set by the user
    quantum_years: float  # z, from the scenario
    at_risk: bool
    years_exposed: float  # x + y - z when positive


def mosca(
    data: str, *, shelf_years: float, migration_years: float, scenarios: list[Scenario]
) -> list[Risk]:
    if shelf_years < 0 or migration_years < 0:
        raise ValueError("years cannot be negative")
    out = []
    for s in scenarios:
        exposed = shelf_years + migration_years - s.years.value
        out.append(
            Risk(data, s.name, shelf_years, migration_years, s.years.value, exposed > 0,
                 round(max(exposed, 0.0), 2))
        )  # fmt: skip
    return out


# ---------------------------------------------------------------- input files


class QuantumError(ValueError):
    pass


def _toml(text: str) -> dict[str, object]:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as err:
        raise QuantumError(str(err)) from None


def _number(table: dict[str, object], key: str, where: str, low: float, high: float) -> float:
    value = table.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float) or not low <= value <= high:
        raise QuantumError(f"{where}: {key} must be a number from {low:g} to {high:g}")
    return float(value)


def _name(table: dict[str, object], key: str, where: str) -> str:
    value = table.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > 80:
        raise QuantumError(f"{where}: {key} must be a short text")
    return value.strip()


def _tables(doc: dict[str, object], key: str) -> list[dict[str, object]]:
    value = doc.get(key, [])
    if not isinstance(value, list) or not all(isinstance(t, dict) for t in value):
        raise QuantumError(f"{key}: expected [[{key}]] tables")
    return value


@dataclass(frozen=True, slots=True)
class RiskPlan:
    year: int
    risks: list[Risk]
    scenarios: list[Scenario]


def parse_risk(text: str) -> RiskPlan:
    doc = _toml(text)
    year = int(_number(doc, "year", "file", 2000, 2100))
    migration = _number(doc, "migration_years", "file", 0, 100)
    scenarios = [
        Scenario(_name(t, "name", f"scenario {n}"),
                 Value(_number(t, "years", f"scenario {n}", 0, 200), "assumed",
                       _name(t, "source", f"scenario {n}")),
                 _name(t, "source", f"scenario {n}"))
        for n, t in enumerate(_tables(doc, "scenario"), 1)
    ] or default_scenarios(year)  # fmt: skip
    risks = []
    for n, t in enumerate(_tables(doc, "data"), 1):
        where = f"data {n}"
        risks += mosca(_name(t, "name", where),
                       shelf_years=_number(t, "secrecy_years", where, 0, 200),
                       migration_years=_number(t, "migration_years", where, 0, 100)
                       if "migration_years" in t else migration, scenarios=scenarios)  # fmt: skip
    if not risks:
        raise QuantumError("no [[data]] tables")
    return RiskPlan(year, risks, scenarios)


def parse_network(text: str) -> tuple[FibreSystem, list[QkdLink]]:
    doc = _toml(text)
    system_name = doc.get("system", "gys")
    if system_name not in FIBRE_SYSTEMS:
        raise QuantumError(f"system must be one of {', '.join(FIBRE_SYSTEMS)}")
    system = FIBRE_SYSTEMS[str(system_name)]
    links = []
    for n, t in enumerate(_tables(doc, "link"), 1):
        where = f"link {n}"
        a, b = _name(t, "a", where), _name(t, "b", where)
        kind = t.get("kind", "fibre")
        if kind == "fibre":
            links.append(fibre_link(a, b, _number(t, "km", where, 0, 1000), system))
        elif kind == "satellite":
            seconds = _number(t, "pass_seconds", where, 1, 1000)
            links.append(QkdLink(a, b, "satellite", 0.0,
                                 Value(SATELLITE_KEY_RATE.value, "modelled",
                                       f"Micius's measured rate applied to this link: "
                                       f"{SATELLITE_KEY_RATE.source}"),
                                 f"only during a night-time pass: about "
                                 f"{satellite_key_bits(seconds):,.0f} bits per {seconds:.0f} s "
                                 "pass"))  # fmt: skip
        else:
            raise QuantumError(f"{where}: kind must be fibre or satellite")
    if not links:
        raise QuantumError("no [[link]] tables")
    return system, links
