"""The twin's rules without a database: aliases, identity, forgetting, differences, scores."""

from datetime import UTC, datetime, timedelta

import pytest
from support.scenarios import EXAMPLES

from twinlock.core.priority import DEFAULT_WEIGHTS, Facts, WeightsError, parse_weights, score
from twinlock.core.twin import (
    AliasError,
    ServiceView,
    Snapshot,
    active,
    combine,
    differences,
    identify,
    parse_aliases,
    profile_for,
)

ALIASES = parse_aliases(
    """
shared = ["203.0.113.5"]

[[machine]]
name = "core"
addresses = ["198.51.100.10"]
names = ["core.example"]
kind = "payroll"
secrecy_years = 30

[[network]]
cidr = "203.0.113.64/26"
profile = "satellite"
kind = "atm"

[[network]]
cidr = "198.51.100.0/24"
profile = "lan"
"""
)


def test_identity() -> None:
    assert identify(ALIASES, "198.51.100.10").key == "alias:core"
    # A client can send any name: it only picks a machine that has addresses if a probe saw it.
    asked = identify(ALIASES, "198.51.100.99", ("core.example",))
    assert asked.key == "ip:198.51.100.99"
    assert asked.warning is not None
    assert "core" in asked.warning
    assert identify(ALIASES, "198.51.100.99", ("core.example",), probed=True).key == "alias:core"
    assert identify(ALIASES, "198.51.100.11", ("b.example", "a.example")).label == "a.example"
    assert identify(ALIASES, "198.51.100.11").key == "ip:198.51.100.11"
    assert identify(ALIASES, "gone.example").key == "name:gone.example"
    assert identify(ALIASES, "203.0.113.5", ("x.example",)).key == "name:x.example"
    assert identify(ALIASES, "203.0.113.5").key == "shared:203.0.113.5"
    assert identify(ALIASES, "203.0.113.70").kind == "atm"


def test_a_link_is_as_exposed_as_its_most_exposed_end() -> None:
    assert profile_for(ALIASES, "203.0.113.70", "198.51.100.20") == "satellite"
    assert profile_for(ALIASES, "198.51.100.30", "198.51.100.20") == "lan"
    assert profile_for(ALIASES, "192.0.2.1", "192.0.2.2") == "unknown"
    assert profile_for(ALIASES, None, "198.51.100.20") == "unknown"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("nonsense = [", "not valid TOML"),
        ("[[server]]\nname = 'x'", "unknown section"),
        ("[[machine]]\naddresses = ['198.51.100.1']", "needs a name"),
        ("[[machine]]\nname = 'x'\ncolour = 'red'", "unknown key"),
        ("[[machine]]\nname = 'x'\naddresses = ['not-an-ip']", "does not appear"),
        ("[[machine]]\nname = 'x'\nsecrecy_years = -1", "number of years"),
        (
            "[[machine]]\nname = 'a'\naddresses = ['198.51.100.1']\n"
            "[[machine]]\nname = 'b'\naddresses = ['198.51.100.1']",
            "list it under shared",
        ),
        ("[[network]]\ncidr = '198.51.100.0/24'\nprofile = 'pigeon'", "profile must be"),
        ("[[network]]\ncidr = 'everything'", "network 1"),
    ],
)
def test_bad_alias_files_are_refused(text: str, message: str) -> None:
    with pytest.raises(AliasError, match=message):
        parse_aliases(text)


def test_forgetting() -> None:
    now = datetime(2026, 11, 30, tzinfo=UTC)
    month = timedelta(days=30)
    assert active(now - timedelta(days=29), now, month)
    assert not active(now - timedelta(days=31), now, month)
    assert not active(now + timedelta(seconds=1), now, month)  # not seen yet on that day
    assert not active(None, now, month)


def test_one_doubt_is_unknown() -> None:
    assert combine(["pq", "pq"]) == "pq"
    assert combine(["pq", "unknown"]) == "unknown"
    assert combine(["pq", "classical", "unknown"]) == "classical"
    assert combine([]) == "unknown"


def _view(state: str, version: str = "TLS 1.3") -> ServiceView:
    return ServiceView(
        "m.example", "ip:198.51.100.1", 443, "tcp", "tls", state, (version,), ("x25519",), None
    )


def test_differences() -> None:
    key = ("ip:198.51.100.1", 443, "tcp", "tls")
    at = datetime(2026, 11, 1, tzinfo=UTC)
    old = Snapshot(
        at,
        {"ip:198.51.100.1": "m.example", "ip:192.0.2.1": "pc"},
        {key: _view("classical", "TLS 1.2")},
        {("ip:192.0.2.1", key)},
    )
    new = Snapshot(at, {"ip:198.51.100.1": "m.example"}, {key: _view("pq")}, set())
    kinds = [c.kind for c in differences(old, new)]
    assert sorted(kinds) == ["link_gone", "machine_gone", "state_changed", "version_changed"]


def test_every_score_shows_its_arithmetic() -> None:
    w = parse_weights()
    s = score(
        Facts(
            "atm-switch", "classical", frozenset({"server"}), "atm", frozenset({"satellite", "lan"})
        ),
        w,
    )
    # 1 (classical) x 1.0 (satellite) x (10 years [atm] + 0.5 [server] + 2 [atm in the field])
    assert s.total == 12.5
    assert "satellite" in s.explain()
    assert "= 12.5" in s.explain()
    assert {t.origin for t in s.terms} == {"assumed"}
    declared = score(
        Facts(
            "core", "unknown", frozenset({"no_answer"}), "payroll", frozenset(), secrecy_years=30
        ),
        w,
    )
    assert declared.total == round(0.5 * 0.6 * (30 + 1.0), 2)
    assert "declared" in declared.explain()
    assert score(Facts("x", "pq", frozenset({"ok"}), None, frozenset()), w).total == 0


def test_weights_file() -> None:
    w = parse_weights("[exposure]\nsatellite = 0.5\n[forget]\nafter_days = 60\n")
    assert w.exposure["satellite"] == 0.5
    assert w.exposure["lan"] == 0.2  # the rest keeps the defaults
    assert w.forget_days == 60
    assert parse_weights(DEFAULT_WEIGHTS).exposure == parse_weights().exposure


@pytest.mark.parametrize(
    "text",
    [
        "[colours]\nred = 1",
        "[exposure]\nsatellite = 2",
        "[exposure]\nlan = 'low'",
        "[forget]\nafter_days = 0",
        "[state]\npq = -1",
        "[forget]\nafter_days = 30\nbefore = 1",
        "[exposure]\nlan = true",
    ],
)
def test_bad_weights_are_refused(text: str) -> None:
    with pytest.raises(WeightsError):
        parse_weights(text)


def test_the_example_files_are_the_defaults_and_valid() -> None:
    weights = (EXAMPLES / "weights.toml").read_text(encoding="utf-8")
    assert weights == DEFAULT_WEIGHTS, "regenerate examples/weights.toml from DEFAULT_WEIGHTS"
    aliases = parse_aliases((EXAMPLES / "aliases.toml").read_text(encoding="utf-8"))
    assert identify(aliases, "198.51.100.12").key == "alias:payroll"
    assert profile_for(aliases, "203.0.113.100", "198.51.100.10") == "satellite"
