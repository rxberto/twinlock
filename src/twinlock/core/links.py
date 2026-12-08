"""Link profiles for the simulator: how long a round trip takes, how fast and
how lossy a kind of link is, and where each number comes from.

Every number carries its origin: `measured` (a published measurement),
`modelled` (worked out, for example from physics) or `assumed` (no source
found; a value chosen and said so). examples/links.toml shows the defaults
and the user can replace them. Sources are listed in docs/simulator/README.md.
"""

import tomllib
from dataclasses import dataclass

DEFAULT_LINKS = """\
# Link profiles for `twinlock simulate`. Every number says where it comes
# from: measured (a published measurement), modelled (worked out) or assumed
# (no source found). References [Rn] are listed in docs/simulator/README.md.
# Change them to fit your network.

[profile.lan]
description = "Wired office Ethernet"
rtt_ms = [0.5, "assumed"]
down_mbps = [1000, "measured", "R1 IEEE 802.3 1000BASE-T"]
up_mbps = [1000, "measured", "R1 IEEE 802.3 1000BASE-T"]
loss = [0.0, "assumed"]
mtu = [1500, "measured", "R2 RFC 894"]

[profile.fibre]
description = "Fibre to the home or office"
rtt_ms = [10, "measured", "R3 FCC MBA 2023: fibre idle latency 7-14 ms"]
down_mbps = [500, "measured", "R3 FCC MBA 2023: mean advertised 586 down"]
up_mbps = [500, "measured", "R3 FCC MBA 2023: mean advertised 528 up"]
loss = [0.001, "assumed", "R3: 0-3% of fibre users see 1% or more at peak"]
mtu = [1500, "assumed"]

[profile.adsl]
description = "ADSL2+ copper line"
rtt_ms = [30, "measured", "R3 FCC MBA 2023: DSL idle latency 23-34 ms"]
down_mbps = [16, "measured", "R5 ITU-T G.992.5: required net rate 16 Mbit/s"]
up_mbps = [0.8, "measured", "R5 ITU-T G.992.5: required net rate 0.8 Mbit/s"]
loss = [0.002, "assumed", "R3: 0-4% of DSL users see 1% or more at peak"]
mtu = [1492, "assumed", "PPPoE, RFC 2516"]

[profile.wifi]
description = "Wi-Fi hop into an office or home network"
rtt_ms = [3, "assumed"]
down_mbps = [300, "assumed", "R6 Ookla: median Wi-Fi download 329 Mbit/s"]
up_mbps = [150, "assumed"]
loss = [0.001, "assumed", "after the radio's own retransmissions"]
mtu = [1500, "assumed"]

[profile.internet]
description = "A broadband path across the internet between two organisations"
rtt_ms = [30, "assumed", "R4 Ookla: 9 ms to the nearest test server, longer between organisations"]
down_mbps = [100, "measured", "R4 Ookla Speedtest Global Index 2025: fixed median 106.8 down"]
up_mbps = [50, "measured", "R4 Ookla Speedtest Global Index 2025: fixed median 57.0 up"]
loss = [0.001, "assumed"]
mtu = [1500, "assumed"]

[profile.4g]
description = "LTE mobile"
rtt_ms = [45, "measured", "R7 Opensignal: UK 46 ms; R8 Ookla: T-Mobile 46 ms"]
down_mbps = [30, "assumed", "no clean 4G-only median found"]
up_mbps = [8, "assumed"]
loss = [0.001, "assumed", "the radio retransmits most losses itself"]
mtu = [1428, "assumed", "tunnel overhead in the mobile core"]

[profile.5g]
description = "5G mobile"
rtt_ms = [35, "measured", "R9 Opensignal Europe Q1 2026: 5G NSA 39.5 ms, 5G+ 32.6 ms"]
down_mbps = [200, "measured", "R8 Ookla US H2 2025: 309; R10 Opensignal Sweden: 219"]
up_mbps = [14, "measured", "R8 Ookla US H2 2025: 13.6"]
loss = [0.001, "assumed"]
mtu = [1428, "assumed", "tunnel overhead in the mobile core"]

[profile.leo]
description = "Low-earth-orbit satellite broadband (Starlink and similar)"
rtt_ms = [40, "measured", "R11 Ookla Q1 2025: 45 ms; R12 Starlink: 25.7 ms at peak hour"]
down_mbps = [134, "measured", "R13 Ookla US H2 2025"]
up_mbps = [19, "measured", "R13 Ookla US H2 2025"]
loss = [0.005, "assumed", "R14: above 10% in some countries; no typical value found"]
mtu = [1500, "assumed"]

[profile.geo]
description = "Geostationary satellite broadband (Viasat, Hughes and similar)"
rtt_ms = [680, "measured", "R11 Ookla Q1 2025: HughesNet 683, Viasat 684 (physics: 477 at least)"]
down_mbps = [48, "measured", "R11 Ookla Q1 2025: Hughes 47.8, Viasat 49.1"]
up_mbps = [4.4, "measured", "R11 Ookla Q1 2025: Hughes 4.44"]
loss = [0.005, "assumed"]
mtu = [1500, "assumed"]

[profile.iot_satellite]
description = "Narrowband satellite for machines (Iridium Certus 100, Inmarsat BGAN)"
rtt_ms = [1000, "measured", "R15 RIPE 71: BGAN 802/1040/1644 ms min/avg/max"]
down_mbps = [0.088, "measured", "R16 Iridium Certus 100: 88 kbit/s"]
up_mbps = [0.022, "measured", "R16 Iridium Certus 100: 22 kbit/s"]
loss = [0.01, "assumed"]
mtu = [1500, "assumed", "no source found"]

[profile.orbcomm]
description = "ORBCOMM low-orbit narrowband satellite (VHF), for machines"
rtt_ms = [600, "assumed", "replaced minute by minute by the distance to the satellite in view"]
down_mbps = [0.0048, "measured", "R17 ORBCOMM architecture: subscriber downlink 4,800 bit/s"]
up_mbps = [0.0024, "measured", "R17 ORBCOMM architecture: subscriber uplink 2,400 bit/s"]
loss = [0.01, "assumed"]
mtu = [1500, "assumed", "no source found"]

# Which simulator profile a link profile of the twin (alias file) stands for.
# "satellite" without saying which: both kinds are tried; if they disagree, the
# answer is "not known" until the alias file says which (slowest kind last).
[twin]
lan = "lan"
fibre = "fibre"
internet = "internet"
4g = "4g"
5g = "5g"
satellite = ["geo", "iot_satellite"]
wifi = "wifi"
adsl = "adsl"
leo = "leo"
geo = "geo"
iot_satellite = "iot_satellite"

# How long a client waits before giving up, in seconds, by kind of machine.
[timeout_s]
default = [30, "assumed", "a common connect timeout in client libraries"]
atm = [10, "assumed", "payment terminals give up early"]

[verdict]
slower_when = [1.5, "assumed", "50% more time than today, at the median"]
breaks_when = [0.05, "assumed", "fails in 5% of attempts or more"]
model_margin = [0.15, "measured", "largest exam error 14.3%, docs/simulator/calibration.md"]
"""

ORIGINS = ("measured", "modelled", "assumed")
_FIELDS = ("rtt_ms", "down_mbps", "up_mbps", "loss", "mtu")


class LinksError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Value:
    """A number and where it comes from."""

    value: float
    origin: str
    source: str = ""


@dataclass(frozen=True, slots=True)
class Profile:
    name: str
    description: str
    rtt_ms: Value
    down_mbps: Value
    up_mbps: Value
    loss: Value
    mtu: Value

    def with_values(self, **numbers: float) -> "Profile":
        """The same profile with some numbers replaced (they become assumed)."""
        fields = {f: getattr(self, f) for f in _FIELDS}
        for key, number in numbers.items():
            if key not in _FIELDS:
                raise LinksError(f"unknown field {key}")
            fields[key] = Value(float(number), "assumed", "changed for this run")
        return Profile(self.name, self.description, **fields)


@dataclass(frozen=True, slots=True)
class Links:
    profiles: dict[str, Profile]
    twin: dict[str, list[str]]
    timeout_s: dict[str, Value]
    slower_when: Value
    breaks_when: Value
    model_margin: Value

    def for_twin_all(self, profile: str) -> list[Profile]:
        """The simulator profiles a twin link profile may stand for (empty: not known)."""
        names = self.twin.get(profile, [profile])
        return [self.profiles[n] for n in names if n in self.profiles]

    def for_twin(self, profile: str) -> Profile | None:
        """The one simulator profile for a twin link profile; None when not known or ambiguous."""
        found = self.for_twin_all(profile)
        return found[0] if len(found) == 1 else None

    def timeout(self, kind: str | None) -> Value:
        return self.timeout_s.get(kind or "", self.timeout_s["default"])


def _value(raw: object, where: str, *, positive: bool = False) -> Value:
    if not isinstance(raw, list) or not 2 <= len(raw) <= 3:
        raise LinksError(f"{where}: expected [number, origin] or [number, origin, source]")
    number, origin, *rest = raw
    if isinstance(number, bool) or not isinstance(number, int | float):
        raise LinksError(f"{where}: the first item must be a number")
    if origin not in ORIGINS:
        raise LinksError(f"{where}: origin must be one of {', '.join(ORIGINS)}")
    source = rest[0] if rest else ""
    if not isinstance(source, str):
        raise LinksError(f"{where}: the source must be text")
    if number < 0 or (positive and number <= 0):
        raise LinksError(f"{where}: must be {'above' if positive else 'at least'} 0")
    return Value(float(number), origin, source)


def parse_links(text: str) -> Links:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as err:
        raise LinksError(f"not valid TOML: {err}") from None
    unknown = set(data) - {"profile", "twin", "timeout_s", "verdict"}
    if unknown:
        raise LinksError(f"unknown section(s): {', '.join(sorted(unknown))}")
    profiles: dict[str, Profile] = {}
    raw_profiles = data.get("profile", {})
    if not isinstance(raw_profiles, dict) or not raw_profiles:
        raise LinksError("at least one [profile.NAME] is needed")
    for name, table in raw_profiles.items():
        where = f"profile.{name}"
        if not isinstance(table, dict):
            raise LinksError(f"{where}: must be a table")
        extra = set(table) - {*_FIELDS, "description"}
        if extra:
            raise LinksError(f"{where}: unknown key(s): {', '.join(sorted(extra))}")
        missing = [f for f in _FIELDS if f not in table]
        if missing:
            raise LinksError(f"{where}: missing {', '.join(missing)}")
        values = {
            f: _value(table[f], f"{where}.{f}", positive=f in {"down_mbps", "up_mbps", "mtu"})
            for f in _FIELDS
        }
        if values["loss"].value >= 1:
            raise LinksError(f"{where}.loss: must be below 1")
        if values["mtu"].value < 576:
            raise LinksError(f"{where}.mtu: at least 576 bytes (RFC 791)")
        profiles[name] = Profile(name, str(table.get("description", name)), **values)
    raw_twin = data.get("twin", {})
    if not isinstance(raw_twin, dict):
        raise LinksError("[twin]: each entry names a profile or a list of profiles")
    twin: dict[str, list[str]] = {}
    for key, target in raw_twin.items():
        names = [target] if isinstance(target, str) else target
        if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names):
            raise LinksError(f"[twin].{key}: name a profile or a list of profiles")
        for name in names:
            if name not in profiles:
                raise LinksError(f"[twin].{key}: no profile called {name}")
        twin[key] = names
    timeouts = {
        k: _value(v, f"timeout_s.{k}", positive=True) for k, v in data.get("timeout_s", {}).items()
    }
    if "default" not in timeouts:
        raise LinksError("[timeout_s] needs a default")
    verdict = data.get("verdict", {})
    try:
        slower = _value(verdict["slower_when"], "verdict.slower_when", positive=True)
        breaks = _value(verdict["breaks_when"], "verdict.breaks_when", positive=True)
        margin = _value(verdict["model_margin"], "verdict.model_margin")
    except KeyError as err:
        raise LinksError(f"[verdict] needs {err.args[0]}") from None
    return Links(profiles, twin, timeouts, slower, breaks, margin)


def default_links() -> Links:
    return parse_links(DEFAULT_LINKS)
