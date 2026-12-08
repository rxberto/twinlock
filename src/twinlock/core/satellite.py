"""A machine on a low-orbit satellite link, hour by hour.

A low-orbit satellite is only in view for a few minutes at a time. A
connection can start only while one is above the horizon (10 degrees, as is
usual for a usable link) and must finish before the machine gives up. For
each hour of a day, minute by minute, Twinlock works out whether a connection
started then would get through today and after the change:

- no_link: no satellite in view during the hour, today or after;
- breaks with "already_fails": a satellite is there, but even today's
  handshake does not get through;
- works: after the change, connections get through at every moment they get
  through today;
- partial: at fewer moments (the handshake no longer fits in what is left of
  some passes);
- unknown: the stored orbits are more than 14 days from the day asked;
- breaks: never in that hour, though they do today.

The round trip follows the satellite: up to it and down to a gateway assumed
as far away, and back (bent pipe), plus processing in the network (assumed).
The link's speed and losses come from its profile.

Remedies, from the cheapest (an assumed order you can read below): a short
chain, session resumption, certificate compression, keeping the connection
open. The recommended one is the cheapest that works in every hour that has a
satellite.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from twinlock.core import orbits
from twinlock.core.links import Links, Profile, Value
from twinlock.core.simulate import Change, simulate

MIN_ELEVATION = 10.0
PROCESSING_MS = Value(500.0, "assumed", "queueing and processing in a narrowband satellite network")
STEP = timedelta(seconds=20)  # the same step as the passes
TRIALS = 60

# Cheapest first: a server setting, then both ends' settings, then a library
# that supports compression, then a change to the application. All assumed.
REMEDY_COST = {"short_chain": 1, "resumption": 2, "compression": 3, "keep_open": 4}
REMEDIES = tuple(REMEDY_COST)
NEEDS_FIRST_HANDSHAKE = {"resumption", "keep_open"}


@dataclass(frozen=True, slots=True)
class Hour:
    hour: int  # local hour, 0 to 23
    today: float  # share of the hour's minutes a new connection gets through today
    after: float  # the same after the change
    result: str  # works, partial, breaks, no_link
    cause: str  # none, no_satellite, timeout, pass_too_short
    why: str
    passes: int  # satellites seen during the hour
    longest_minutes: float  # the longest time a satellite stays in view within the hour
    today_s: float | None  # modelled handshake time, median, seconds
    after_s: float | None


@dataclass(frozen=True, slots=True)
class Freshness:
    epoch: datetime
    age_days: float
    stale: bool


def freshness(stored: orbits.Stored, day: date) -> Freshness:
    at = datetime.combine(day, time(12), tzinfo=UTC)
    return Freshness(stored.oldest_epoch, round(stored.age_days(at), 1), stored.stale(at))


class _Timer:
    """Modelled handshake time on this link, for a round trip; cached by 50 ms."""

    def __init__(self, profile: Profile, change: Change, timeout_s: float) -> None:
        self.profile, self.change, self.timeout_s = profile, change, timeout_s
        self.cache: dict[int, float] = {}

    def seconds(self, rtt_ms: float) -> float:
        key = int(rtt_ms // 50)
        if key not in self.cache:
            p = self.profile.with_values(rtt_ms=(key + 0.5) * 50)
            out = simulate(p, self.change, timeout_s=self.timeout_s * 10, trials=TRIALS)
            self.cache[key] = out.median_ms / 1000
        return self.cache[key]


def _sky(
    stored: orbits.Stored, site: orbits.Site, start: datetime, end: datetime
) -> tuple[list[orbits.Pass], dict[datetime, tuple[float, float]]]:
    """Passes, and for each minute: seconds left in view and the round trip (ms)."""
    found = orbits.passes(stored.satellites, site, start, end, min_elevation=MIN_ELEVATION)
    minutes: dict[datetime, tuple[float, float]] = {}
    t = start
    while t < end:
        best: tuple[float, float] | None = None
        for p in found:
            if p.start <= t < p.end:
                sat = next(s for s in stored.satellites if s.name == p.satellite)
                where = sat.ecef(t)
                if where is None:
                    continue
                rtt = orbits.look(site, where).round_trip_ms + PROCESSING_MS.value
                left = (p.end - t).total_seconds()
                if best is None or left > best[0]:
                    best = (left, rtt)
        if best is not None:
            minutes[t] = best
        t += STEP
    return found, minutes


def hours(
    stored: orbits.Stored,
    site: orbits.Site,
    profile: Profile,
    change: Change,
    links: Links,
    *,
    kind: str | None,
    day: date,
    timezone: str = "UTC",
    keep_open: bool = False,
    timeout: Value | None = None,
) -> list[Hour]:
    from twinlock.core.simulate import TODAY

    zone = ZoneInfo(timezone)
    start = datetime.combine(day, time(0), tzinfo=zone).astimezone(UTC)
    end = start + timedelta(days=1)
    if freshness(stored, day).stale:
        # Old elements put the satellites in the wrong place: say nothing about the hours.
        why = (
            "The stored orbits are too far from this day to say where the satellites are: "
            "not known. Use recent orbital elements."
        )
        return [Hour(h, 0.0, 0.0, "unknown", "stale_elements", why, 0, 0.0, None, None)
                for h in range(24)]  # fmt: skip
    found, minutes = _sky(stored, site, start, end)
    waits = timeout or links.timeout(kind)
    limit = waits.value / (1 + links.model_margin.value)
    today_timer = _Timer(profile, TODAY, limit)
    after_timer = _Timer(profile, change, limit)
    out = []
    for h in range(24):
        a, b = start + timedelta(hours=h), start + timedelta(hours=h + 1)
        in_hour = [p for p in found if p.end > a and p.start < b]
        ok_today = ok_after = total = 0
        times_today: list[float] = []
        times_after: list[float] = []
        timeout_hit = False
        t = a
        while t < b:
            total += 1
            if t in minutes:
                left, rtt = minutes[t]
                today_s = today_timer.seconds(rtt)
                # On an open connection a request costs one round trip (modelled).
                after_s = rtt / 1000 if keep_open else after_timer.seconds(rtt)
                times_today.append(today_s)
                times_after.append(after_s)
                if today_s <= limit and today_s <= left:
                    ok_today += 1
                if after_s > limit:
                    timeout_hit = True
                elif after_s <= left:
                    ok_after += 1
            t += STEP
        longest = max(
            ((min(p.end, b) - max(p.start, a)).total_seconds() / 60 for p in in_hour), default=0.0
        )
        today_share, after_share = ok_today / total, ok_after / total
        median_today = sorted(times_today)[len(times_today) // 2] if times_today else None
        median_after = sorted(times_after)[len(times_after) // 2] if times_after else None
        if not times_today:
            result, cause = "no_link", "no_satellite"
            why = "No satellite is in view in this hour: no connection, today or after the change."
        elif ok_today == 0:
            result, cause = "breaks", "already_fails"
            why = (
                f"Already fails today: the handshake takes about {median_today:.0f} s and the "
                f"machine waits {waits.value:g} s."
            )
        elif ok_after == 0:
            result = "breaks"
            cause = "timeout" if timeout_hit else "pass_too_short"
            why = (
                f"The new handshake takes about {median_after:.0f} s and the machine waits "
                f"{waits.value:g} s (less {links.model_margin.value:.0%} for the model's error)."
                if timeout_hit
                else "The new handshake does not fit in what is left of any pass in this hour."
            )
        elif ok_after >= ok_today:
            result, cause = "works", "none"
            why = (
                f"A satellite is in view for up to {longest:.0f} minutes; the handshake takes "
                f"about {median_after:.1f} s."
            )
        else:
            result, cause = "partial", "pass_too_short"
            why = (
                "Connections started near the end of a pass no longer finish before the "
                "satellite sets: the handshake is longer."
            )
        out.append(
            Hour(
                hour=h, today=round(today_share, 3), after=round(after_share, 3), result=result,
                cause=cause, why=why, passes=len(in_hour), longest_minutes=round(longest, 1),
                today_s=None if median_today is None else round(median_today, 2),
                after_s=None if median_after is None else round(median_after, 2),
            )
        )  # fmt: skip
    return out


@dataclass(frozen=True, slots=True)
class Remedy:
    name: str
    cost: int
    cost_origin: str
    works_hours: int  # hours with a satellite where it works
    hours_with_link: int
    hours: list[Hour]


def remedies(
    stored: orbits.Stored,
    site: orbits.Site,
    profile: Profile,
    change: Change,
    links: Links,
    *,
    kind: str | None,
    day: date,
    timezone: str = "UTC",
    timeout: Value | None = None,
) -> list[Remedy]:
    """Each remedy on top of the change, cheapest first.

    Session resumption and keeping the connection open both start from one
    full handshake with the change. If that never gets through in the day,
    neither can help: every hour with a satellite breaks for them.
    """
    base = hours(stored, site, profile, change, links, kind=kind, day=day,
                 timezone=timezone, timeout=timeout)  # fmt: skip
    first_possible = any(h.after > 0 for h in base)
    out = []
    for name in REMEDIES:
        keep_open = name == "keep_open"
        if name == "short_chain":
            variant = Change(change.kem, change.signature, "short", change.client_cert)
        elif name in {"resumption", "compression"}:
            variant = Change(change.kem, change.signature, change.chain, change.client_cert, name)
        else:
            variant = change
        found = hours(stored, site, profile, variant, links, kind=kind, day=day,
                      timezone=timezone, keep_open=keep_open, timeout=timeout)  # fmt: skip
        if name in NEEDS_FIRST_HANDSHAKE and not first_possible:
            found = [_no_first_handshake(h) for h in found]
        with_link = [h for h in found if h.result != "no_link"]
        works = sum(1 for h in with_link if h.result == "works")
        out.append(Remedy(name, REMEDY_COST[name], "assumed", works, len(with_link), found))
    return sorted(out, key=lambda r: r.cost)


def _no_first_handshake(h: Hour) -> Hour:
    if h.result in {"no_link", "unknown"}:
        return h
    return Hour(h.hour, h.today, 0.0, "breaks", "no_first_handshake",
                "It needs one full handshake first, and with the change that never gets "
                "through in this day.", h.passes, h.longest_minutes, h.today_s, None)  # fmt: skip


def recommend(found: list[Remedy]) -> Remedy | None:
    """The cheapest remedy that works in every hour with a satellite, else the most helpful."""
    for r in found:
        if r.hours_with_link and r.works_hours == r.hours_with_link:
            return r
    best = max(found, key=lambda r: (r.works_hours, -r.cost), default=None)
    return best if best is not None and best.works_hours > 0 else None
