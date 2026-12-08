"""The simulator's model. Sizes come from the standards (FIPS 203, FIPS 204,
RFC 7748) and times are checked against the lab (tests/integration/test_lab.py);
here, the properties any honest model must have."""

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from twinlock.core.links import DEFAULT_LINKS, LinksError, default_links, parse_links
from twinlock.core.simulate import PRESETS, TODAY, Change, compare, flights, simulate

LINKS = default_links()


def link(rtt: float, down: float, up: float, loss: float, mtu: int = 1500):  # type: ignore[no-untyped-def]
    return LINKS.profiles["internet"].with_values(
        rtt_ms=rtt, down_mbps=down, up_mbps=up, loss=loss, mtu=mtu
    )


def test_every_default_number_says_where_it_comes_from() -> None:
    for profile in LINKS.profiles.values():
        for field in ("rtt_ms", "down_mbps", "up_mbps", "loss", "mtu"):
            value = getattr(profile, field)
            assert value.origin in {"measured", "modelled", "assumed"}
            if value.origin == "measured":
                assert value.source, f"{profile.name}.{field} is measured but cites nothing"


def test_the_profiles_the_phase_asks_for_are_there() -> None:
    for name in ("fibre", "adsl", "wifi", "4g", "5g", "leo", "geo", "iot_satellite"):
        assert name in LINKS.profiles


def test_satellite_without_more_detail_tries_both_kinds() -> None:
    both = LINKS.for_twin_all("satellite")
    assert [p.name for p in both] == ["geo", "iot_satellite"]
    assert LINKS.for_twin("satellite") is None  # ambiguous: no single profile
    assert LINKS.for_twin("unknown") is None


def test_a_link_that_already_fails_today_still_breaks() -> None:
    impatient = parse_links(DEFAULT_LINKS.replace('atm = [10, "assumed"', 'atm = [1, "assumed"'))
    v = compare(impatient, impatient.profiles["iot_satellite"], PRESETS["hybrid"], kind="atm")
    assert v.result == "breaks"
    assert v.cause == "already_fails"


def test_dtls_is_not_held_to_quic_rules() -> None:
    small = link(30, 10, 10, 0, mtu=1000)
    assert simulate(small, TODAY, transport="quic").cause == "quic_mtu"
    dtls = simulate(small, TODAY, transport="dtls")
    assert dtls.failure == 0
    assert dtls.round_trips == 2


def test_the_timeout_keeps_a_margin_for_the_models_error() -> None:
    # Modelled at about 9.6 s for a cash machine that waits 10 s: within the model's
    # 15% error of the limit, so it is not called safe.
    p = LINKS.profiles["iot_satellite"].with_values(up_mbps=0.03, loss=0)
    change = Change("x25519mlkem768", "ml-dsa-87", "full", True)
    assert 9 < simulate(p, change, timeout_s=60).median_ms / 1000 < 10
    v = compare(LINKS, p, change, kind="atm")
    assert v.result == "breaks"
    assert v.detail["model_margin"].origin == "measured"
    no_margin = parse_links(DEFAULT_LINKS.replace("model_margin = [0.15", "model_margin = [0"))
    assert compare(no_margin, p, change, kind="atm").result != "breaks"


@pytest.mark.parametrize(
    "bad",
    [
        "[profile.a]\nrtt_ms = [1, 'guessed']",
        "[profile.a]\nrtt_ms = 1",
        "[nonsense]\na = 1",
        "[profile.a]\nrtt_ms = [1, 'assumed']\ndown_mbps = [0, 'assumed']",
    ],
)
def test_a_links_file_without_origins_is_refused(bad: str) -> None:
    with pytest.raises(LinksError):
        parse_links(bad)


def test_bytes_grow_with_the_sizes_of_fips_204() -> None:
    # ML-DSA-44/65/87: public key 1,312/1,952/2,592, signature 2,420/3,309/4,627 bytes.
    down = [
        flights(Change("x25519mlkem768", s)).down for s in ("ml-dsa-44", "ml-dsa-65", "ml-dsa-87")
    ]
    assert down[1] - down[0] == 2 * (1952 - 1312 + 3309 - 2420) + (3309 - 2420)
    assert down[2] - down[1] == 2 * (2592 - 1952 + 4627 - 3309) + (4627 - 3309)


def test_the_hybrid_key_exchange_adds_the_ml_kem_768_sizes() -> None:
    # FIPS 203: encapsulation key 1,184 and ciphertext 1,088 bytes.
    before, after = flights(TODAY), flights(PRESETS["hybrid"])
    assert after.client_hello - before.client_hello == 1184 + 32 + 4
    assert after.server - before.server == 1088


def test_more_certificate_bytes_than_the_first_window_cost_a_round_trip() -> None:
    near = link(50, 1000, 1000, 0)
    today = simulate(near, TODAY, trials=1)
    big = simulate(near, Change("x25519mlkem768", "ml-dsa-87", "full"), trials=1)
    assert big.round_trips == today.round_trips + 1
    assert big.median_ms - today.median_ms == pytest.approx(50, abs=5)


def test_quic_cannot_cross_a_link_with_a_small_mtu() -> None:
    narrow = link(30, 10, 10, 0, mtu=1200)
    out = simulate(narrow, TODAY, transport="udp")
    assert out.failure == 1
    assert out.cause == "quic_mtu"


def test_a_middlebox_that_drops_split_hellos_breaks_the_hybrid() -> None:
    mobile = LINKS.profiles["4g"]
    assert simulate(mobile, TODAY, split_hello_dropped=True).failure == 0
    out = simulate(mobile, PRESETS["hybrid"], split_hello_dropped=True)
    assert out.failure == 1
    assert out.cause == "split_hello"


def test_a_tiny_link_breaks_a_terminal_that_gives_up_early() -> None:
    big = Change("x25519mlkem768", "ml-dsa-87", "full", True)
    v = compare(LINKS, LINKS.profiles["iot_satellite"], big, kind="atm")
    assert v.result == "breaks"
    assert v.cause == "timeout"
    assert compare(LINKS, LINKS.profiles["iot_satellite"], big).result != "breaks"
    assert v.detail["timeout_s"].origin == "assumed"


def test_an_unknown_link_gives_an_unknown_answer() -> None:
    v = compare(LINKS, None, PRESETS["hybrid"])
    assert v.result == "unknown"
    assert v.today is None


def test_the_hybrid_alone_works_on_fibre() -> None:
    v = compare(LINKS, LINKS.profiles["fibre"], PRESETS["hybrid"])
    assert v.result == "works"
    assert v.after is not None
    assert v.after.origin == "modelled"


def test_the_same_seed_gives_the_same_result() -> None:
    lossy = link(80, 5, 1, 0.05)
    change = PRESETS["hybrid-mldsa65"]
    assert simulate(lossy, change, seed=7) == simulate(lossy, change, seed=7)
    assert simulate(lossy, change, seed=7) != simulate(lossy, change, seed=8)


links_ = st.tuples(
    st.floats(1, 1500),  # RTT, ms
    st.floats(0.02, 1000),  # down, Mbit/s
    st.floats(0.02, 1000),  # up, Mbit/s
    st.floats(0, 0.3),  # loss
)
changes = st.sampled_from([TODAY, *PRESETS.values(), Change("x25519", "ml-dsa-44", "full", True)])


def _not_better(a, b) -> bool:  # type: ignore[no-untyped-def]
    """`b` (worse link) is at least as slow and fails at least as often as `a`."""
    p95_ok = math.isinf(b.p95_ms) or (not math.isinf(a.p95_ms) and b.p95_ms >= a.p95_ms - 1e-6)
    return b.median_ms >= a.median_ms - 1e-6 and b.failure >= a.failure and p95_ok


@settings(max_examples=60, deadline=None)
@given(links_, st.floats(0, 0.3), changes, st.sampled_from(["tcp", "udp"]))
def test_more_loss_is_never_better(base, extra, change, transport) -> None:  # type: ignore[no-untyped-def]
    rtt, down, up, loss = base
    worse = min(loss + extra, 0.6)
    a = simulate(link(rtt, down, up, loss), change, transport=transport, seed=3, trials=60)
    b = simulate(link(rtt, down, up, worse), change, transport=transport, seed=3, trials=60)
    assert _not_better(a, b)


@settings(max_examples=60, deadline=None)
@given(links_, st.floats(1, 50), changes, st.sampled_from(["tcp", "udp"]))
def test_less_speed_is_never_better(base, factor, change, transport) -> None:  # type: ignore[no-untyped-def]
    rtt, down, up, loss = base
    a = simulate(link(rtt, down, up, loss), change, transport=transport, seed=5, trials=60)
    b = simulate(
        link(rtt, down / factor, up / factor, loss), change, transport=transport, seed=5, trials=60
    )
    assert _not_better(a, b)


@settings(max_examples=60, deadline=None)
@given(links_, st.floats(0, 1000), changes)
def test_a_longer_round_trip_is_never_better(base, extra, change) -> None:  # type: ignore[no-untyped-def]
    rtt, down, up, loss = base
    a = simulate(link(rtt, down, up, loss), change, seed=9, trials=60)
    b = simulate(link(rtt + extra, down, up, loss), change, seed=9, trials=60)
    assert _not_better(a, b)
