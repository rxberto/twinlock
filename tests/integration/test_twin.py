"""The twin: idempotent imports, exact differences, forgetting, identity, dependencies, speed."""

import sqlite3
import stat
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from support.scenarios import EXAMPLES

from twinlock import bench
from twinlock.adapters.store.twin_db import Twin
from twinlock.core.twin import Aliases, Sighting, differences, parse_aliases
from twinlock.sources import sightings

MONTH = timedelta(days=30)


def dump(path: Path) -> list[str]:
    with sqlite3.connect(path) as db:
        return list(db.iterdump())


def bank(path: Path, months: tuple[int, ...] = (1, 2)) -> Twin:
    twin = Twin(path, parse_aliases(bench.ALIASES))
    for month in months:
        twin.add(bench.generate(month))
    return twin


def test_importing_the_same_twice_changes_nothing(tmp_path: Path) -> None:
    path = tmp_path / "twin.db"
    sources = [EXAMPLES / "office.pcapng", EXAMPLES / "probe.json"]
    with Twin(path) as twin:
        first = twin.add(sightings(sources))
    before = dump(path)
    with Twin(path) as twin:
        again = twin.add(sightings(sources))
    assert first.new == first.sightings > 0
    assert again.new == 0
    assert dump(path) == before
    with bank(tmp_path / "bank.db") as twin:
        counts = twin.counts()
        assert twin.add(bench.generate(1)).new == 0
        assert twin.counts() == counts


def test_known_changes_give_exactly_those_differences(tmp_path: Path) -> None:
    with bank(tmp_path / "bank.db") as twin:
        old = twin.snapshot(bench.end_of(1), MONTH)
        new = twin.snapshot(bench.end_of(2), MONTH)
    assert differences(old, new) == bench.CHANGES_1_TO_2
    assert differences(new, new) == []


def test_a_machine_not_seen_expires_and_comes_back_with_its_history(tmp_path: Path) -> None:
    atm = bench.BACK_IN_MONTH_3
    with bank(tmp_path / "bank.db", (1, 2, 3)) as twin:
        by_month = {
            m: next(r for r in twin.machines(bench.end_of(m), MONTH) if r.label == atm)
            for m in (1, 2, 3)
        }
    assert by_month[1].active
    assert not by_month[2].active
    assert by_month[3].active
    assert by_month[3].first_seen == by_month[1].first_seen  # same machine, same history
    assert by_month[3].first_seen is not None
    assert by_month[3].first_seen.month == 10


def test_the_bank_has_about_200_machines_and_is_always_the_same(tmp_path: Path) -> None:
    assert bench.generate(1) == bench.generate(1)
    with bank(tmp_path / "bank.db") as twin:
        machines = twin.machines(bench.end_of(1), MONTH)
    assert 190 <= sum(m.active for m in machines) <= 210
    for m in machines:
        assert all(n.endswith(".example") for n in m.names)
        assert all(a.startswith(("192.0.2.", "198.51.100.", "203.0.113.")) for a in m.addresses)


def test_name_and_address_are_one_machine(tmp_path: Path) -> None:
    at = datetime(2026, 10, 2, tzinfo=UTC)
    unresolved = Sighting(
        at,
        "probe.json",
        "files.example",
        443,
        "tcp",
        "tls",
        None,
        ("files.example",),
        "unknown",
        "unresolved",
    )
    seen = Sighting(
        at + timedelta(hours=1),
        "c.pcapng",
        "198.51.100.14",
        443,
        "tcp",
        "tls",
        "192.0.2.15",
        ("files.example",),
        "pq",
        "ok",
        "X25519MLKEM768",
        "TLS 1.3",
    )
    later = Sighting(
        at + timedelta(hours=2),
        "probe2.json",
        "files.example",
        443,
        "tcp",
        "tls",
        None,
        ("files.example",),
        "unknown",
        "unresolved",
    )
    with Twin(tmp_path / "t.db") as twin:
        twin.add([unresolved, seen, later])
        rows = [
            m for m in twin.machines(at + timedelta(days=1), MONTH) if "files.example" in m.names
        ]
        services = twin.snapshot(at + timedelta(days=1), MONTH).services
    assert len(rows) == 1
    assert rows[0].addresses == ("198.51.100.14",)
    assert len(services) == 1  # the name-only service merged into the address's one
    assert next(iter(services.values())).state == "unknown"  # the probe's doubt still counts


def test_machines_behind_one_address_are_not_merged(tmp_path: Path) -> None:
    aliases = parse_aliases('shared = ["203.0.113.5"]\n')
    at = datetime(2026, 10, 2, tzinfo=UTC)

    def seen(name: str) -> Sighting:
        return Sighting(
            at,
            "c.pcapng",
            "203.0.113.5",
            443,
            "tcp",
            "tls",
            "192.0.2.15",
            (name,),
            "pq",
            "ok",
            "X25519MLKEM768",
            "TLS 1.3",
        )

    with Twin(tmp_path / "t.db", aliases) as twin:
        twin.add([seen("a.example"), seen("b.example")])
        labels = {m.label for m in twin.machines(at, MONTH)}
    assert {"a.example", "b.example"} <= labels


def test_the_alias_file_merges_and_warns(tmp_path: Path) -> None:
    aliases = parse_aliases(
        '[[machine]]\nname = "core"\naddresses = ["198.51.100.10", "198.51.100.11"]\n'
        '[[machine]]\nname = "other"\nnames = ["other.example"]\n'
    )
    at = datetime(2026, 10, 2, tzinfo=UTC)
    rows = [
        Sighting(at, "c", "198.51.100.10", 443, "tcp", "tls", "192.0.2.1", (), "pq", "ok"),
        Sighting(at, "c", "198.51.100.11", 443, "tcp", "tls", "192.0.2.1", (), "pq", "ok"),
        Sighting(
            at,
            "c",
            "198.51.100.11",
            8443,
            "tcp",
            "tls",
            "192.0.2.1",
            ("other.example",),
            "pq",
            "ok",
        ),
    ]
    with Twin(tmp_path / "t.db", aliases) as twin:
        stats = twin.add(rows)
        labels = [m.label for m in twin.machines(at, MONTH) if m.active]
    assert labels.count("core") == 1
    assert any("other" in w for w in stats.warnings)


def test_what_depends_on_a_service(tmp_path: Path) -> None:
    with bank(tmp_path / "bank.db") as twin:
        at = bench.end_of(2)
        atms = twin.dependents(twin.find("atm-switch.example")[0], at, MONTH)
        files = twin.dependents(twin.find("files.example:22")[0], at, MONTH)
    assert len(atms) == 60 - len(bench.GONE_IN_MONTH_2)
    assert all(d.depth == 1 for d in atms)
    # Branch servers use the file server, and branch computers use the branch servers.
    assert {d.machine for d in files if d.depth == 1} >= {"branch1.example", "branch4.example"}
    assert any(d.depth == 2 and d.machine.startswith("192.0.2.") for d in files)


def test_the_twin_file_is_private(tmp_path: Path) -> None:
    path = tmp_path / "twin.db"
    Twin(path, Aliases()).close()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.slow
def test_every_question_answers_in_under_200_ms_with_10000_links(tmp_path: Path) -> None:
    at = datetime(2026, 10, 2, tzinfo=UTC)
    rows = [
        Sighting(
            at + timedelta(seconds=n),
            "big.pcapng",
            f"198.51.100.{n % 100}",
            443,
            "tcp",
            "tls",
            f"10.{n // 65536}.{n // 256 % 256}.{n % 256}",
            (),
            "classical",
            "server",
            "x25519",
            "TLS 1.3",
        )
        for n in range(10_000)
    ]
    with Twin(tmp_path / "big.db") as twin:
        twin.add(rows)
        twin.add(
            [
                Sighting(
                    at + timedelta(days=40, seconds=n),
                    "big2.pcapng",
                    f"198.51.100.{n % 100}",
                    443,
                    "tcp",
                    "tls",
                    f"10.{n // 65536}.{n // 256 % 256}.{n % 256}",
                    (),
                    "pq",
                    "ok",
                    "X25519MLKEM768",
                    "TLS 1.3",
                )
                for n in range(0, 10_000, 2)
            ]
        )
        assert twin.counts()["links"] == 10_000
        end = at + timedelta(days=41)
        service = twin.find("198.51.100.7:443")[0]
        questions: dict[str, Callable[[], object]] = {
            "depends": lambda: twin.dependents(service, end, MONTH),
            "changes": lambda: differences(
                twin.snapshot(at + timedelta(days=1), MONTH), twin.snapshot(end, MONTH)
            ),
            "priorities": lambda: twin.facts(end, MONTH),
            "machines": lambda: twin.machines(end, MONTH),
        }
        for name, ask in questions.items():
            ask()  # warm the page cache
            start = time.perf_counter()
            ask()
            took = time.perf_counter() - start
            assert took < 0.2, f"{name} took {took:.3f} s"
