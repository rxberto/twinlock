"""The brakes of the active probes: refuse, and say why."""

import pytest

from twinlock.core.targets import Endpoint, TargetError, endpoints, parse_targets


def test_no_targets_no_probe() -> None:
    for text in ("", "# nothing here\n", "target = []\n"):
        with pytest.raises(TargetError, match="only contacts hosts you list"):
            parse_targets(text)


def test_a_slash_16_is_refused_with_the_reason() -> None:
    with pytest.raises(TargetError, match=r"65,536 addresses.*largest network.*/24"):
        parse_targets('[[target]]\nnetwork = "10.1.0.0/16"\n')


def test_ipv6_networks_are_limited_too() -> None:
    with pytest.raises(TargetError, match="/120"):
        parse_targets('[[target]]\nnetwork = "2001:db8::/64"\n')


def test_a_slash_24_is_the_largest_allowed() -> None:
    (t,) = parse_targets('[[target]]\nnetwork = "192.0.2.0/24"\nports = [443]\n')
    assert len(endpoints([t])) == 254  # not the network's own address nor its broadcast


def test_a_host_not_in_the_list_is_refused() -> None:
    targets = parse_targets('[[target]]\nhost = "intranet.example"\n')
    with pytest.raises(TargetError, match=r"'other\.example' is not in the targets file"):
        endpoints(targets, only="other.example")


def test_only_narrows_to_a_listed_host_or_an_address_in_a_listed_network() -> None:
    text = (
        '[[target]]\nhost = "Intranet.Example."\nports = [443, 8443]\n'
        '[[target]]\nnetwork = "198.51.100.0/30"\n'
    )
    targets = parse_targets(text)
    assert endpoints(targets, only="intranet.example") == [
        Endpoint("intranet.example", 443, "intranet.example"),
        Endpoint("intranet.example", 8443, "intranet.example"),
    ]
    assert endpoints(targets, only="198.51.100.2") == [Endpoint("198.51.100.2", 443, None)]
    with pytest.raises(TargetError):
        endpoints(targets, only="198.51.100.9")


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('[[target]]\nhost = "*.example"\n', "not a host name"),
        ('[[target]]\nhost = "a b.example"\n', "not a host name"),
        ('[[target]]\nhost = "a.example"\nnetwork = "192.0.2.0/30"\n', "either host or network"),
        ('[[target]]\nhost = "a.example"\nports = [0]\n', "not a port"),
        ('[[target]]\nhost = "a.example"\nports = [true]\n', "not a port"),
        ('[[target]]\nhost = "a.example"\nports = []\n', "non-empty list"),
        ('[[target]]\nnetwork = "192.0.2.1/24"\n', "not a network"),
        ('[[target]]\nhost = "a.example"\nretries = 9\n', "unknown key"),
        ("[scan]\nall = true\n", "unknown section"),
        ("[[target]\n", "not valid TOML"),
    ],
)
def test_mistakes_are_explained(text: str, message: str) -> None:
    with pytest.raises(TargetError, match=message):
        parse_targets(text)
