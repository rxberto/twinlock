"""What to change first, with the arithmetic shown.

    score = state x exposure x (years the data must stay secret + years the change takes)

It follows the idea of Mosca's inequality: if data must stay secret for x
years and changing the system takes y years, the change is late as soon as
x + y is longer than the time left before a quantum computer can read
today's recordings. Exposure says how easily the traffic can be recorded
(a satellite link more than a cable in a locked room).

Every weight is an assumption, written in a file the user can edit
(examples/weights.toml shows the defaults). Each score lists its terms and
where each one came from.
"""

import tomllib
from dataclasses import dataclass, field

from twinlock.core.verdict import CLASSICAL, PQ, UNKNOWN

DEFAULT_WEIGHTS = """\
# How Twinlock orders what to change first. Every value is an assumption:
# change it to fit your organisation. Scores show which values they used.

[forget]
after_days = 30         # not seen for this long: inactive, stops counting

[state]                 # how much each key exchange state counts
classical = 1.0
unknown = 0.5           # a doubt: it may well be classical
pq = 0.0

[exposure]              # how easily traffic on each kind of link can be recorded (0 to 1)
lan = 0.2
wifi = 0.5
fibre = 0.4
adsl = 0.6
internet = 0.8
4g = 0.9
5g = 0.9
leo = 1.0
satellite = 1.0
geo = 1.0
iot_satellite = 1.0
unknown = 0.6

[secrecy_years]         # how long the data must stay secret, by kind of machine
default = 5
atm = 10
payroll = 25
mail = 10
provider = 5

[migration_years]       # how long the change takes, by reason
server = 0.5            # a configuration or software update on one server
client = 1.0            # every client has to be updated
old_protocol = 2.0      # the protocol itself has to change
mixed = 1.0
partial = 1.0
failed = 1.0
default = 1.0

[extra_migration_years] # added by kind of machine: equipment in the field is slower
atm = 2.0
"""

_SECTIONS = {
    "forget",
    "state",
    "exposure",
    "secrecy_years",
    "migration_years",
    "extra_migration_years",
}


class WeightsError(ValueError):
    pass


@dataclass(slots=True)
class Weights:
    forget_days: float
    state: dict[str, float]
    exposure: dict[str, float]
    secrecy_years: dict[str, float]
    migration_years: dict[str, float]
    extra_migration_years: dict[str, float]
    source: str = "default weights"


def parse_weights(text: str | None = None, source: str = "your weights file") -> Weights:
    """The defaults, with whatever the user's file changes on top."""
    base = tomllib.loads(DEFAULT_WEIGHTS)
    if text is not None:
        try:
            user = tomllib.loads(text)
        except tomllib.TOMLDecodeError as err:
            raise WeightsError(f"not valid TOML: {err}") from err
        unknown = set(user) - _SECTIONS
        if unknown:
            raise WeightsError(f"unknown section {sorted(unknown)[0]!r}")
        for section, values in user.items():
            if not isinstance(values, dict):
                raise WeightsError(f"{section} must be a table")
            for key, value in values.items():
                if isinstance(value, bool) or not isinstance(value, int | float) or value < 0:
                    raise WeightsError(f"{section}.{key} must be a number, 0 or more")
            base[section].update(values)
    else:
        source = "default weights"
    for section in ("state", "exposure"):
        if any(v > 1 for v in base[section].values()):
            raise WeightsError(f"{section} values go from 0 to 1")
    if base["forget"].get("after_days", 0) <= 0:
        raise WeightsError("forget.after_days must be more than 0")
    if set(base["forget"]) != {"after_days"}:
        raise WeightsError("forget only has after_days")

    def floats(section: str) -> dict[str, float]:
        return {str(k): float(v) for k, v in base[section].items()}

    return Weights(
        forget_days=float(base["forget"]["after_days"]),
        state=floats("state"),
        exposure=floats("exposure"),
        secrecy_years=floats("secrecy_years"),
        migration_years=floats("migration_years"),
        extra_migration_years=floats("extra_migration_years"),
        source=source,
    )


@dataclass(frozen=True, slots=True)
class Term:
    name: str
    value: float
    why: str  # where the value came from
    origin: str  # measured, assumed


@dataclass(slots=True)
class Score:
    subject: str
    total: float
    terms: list[Term] = field(default_factory=list)

    def explain(self) -> str:
        t = {term.name: term for term in self.terms}
        return (
            f"{t['state'].value:g} ({t['state'].why}) x {t['exposure'].value:g} "
            f"({t['exposure'].why}) x ({t['secrecy'].value:g} years secret "
            f"[{t['secrecy'].why}] + {t['migration'].value:g} years to change "
            f"[{t['migration'].why}]) = {self.total:g}"
        )


@dataclass(frozen=True, slots=True)
class Facts:
    """What the twin knows about one service, for scoring."""

    subject: str
    state: str
    reasons: frozenset[str]
    kind: str | None
    profiles: frozenset[str]  # link profiles of its active clients
    secrecy_years: float | None = None  # declared in the alias file


_REASON_ORDER = ("old_protocol", "client", "server", "mixed", "partial", "failed")


def score(f: Facts, w: Weights) -> Score:
    state = w.state.get(f.state, w.state[UNKNOWN])
    state_why = {PQ: "post-quantum", CLASSICAL: "classical"}.get(f.state, "unknown")
    profiles = sorted(f.profiles) or ["unknown"]
    exposure_profile = max(profiles, key=lambda p: w.exposure.get(p, w.exposure["unknown"]))
    exposure = w.exposure.get(exposure_profile, w.exposure["unknown"])
    if f.secrecy_years is not None:
        secrecy, secrecy_why = f.secrecy_years, "declared in the alias file"
    elif f.kind and f.kind in w.secrecy_years:
        secrecy, secrecy_why = w.secrecy_years[f.kind], f"{w.source}, kind {f.kind}"
    else:
        secrecy, secrecy_why = w.secrecy_years["default"], f"{w.source}, default"
    reason = next((r for r in _REASON_ORDER if r in f.reasons), "default")
    migration = w.migration_years.get(reason, w.migration_years["default"])
    migration_why = f"{w.source}, reason {reason}"
    extra = w.extra_migration_years.get(f.kind or "", 0.0)
    if extra:
        migration += extra
        migration_why += f" + {extra:g} for kind {f.kind}"
    total = round(state * exposure * (secrecy + migration), 2)
    return Score(
        subject=f.subject,
        total=total,
        terms=[
            Term("state", state, state_why, "assumed"),
            Term("exposure", exposure, f"{exposure_profile} link", "assumed"),
            Term("secrecy", secrecy, secrecy_why, "assumed"),
            Term("migration", migration, migration_why, "assumed"),
        ],
    )
