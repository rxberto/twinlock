"""The twin: idempotent imports, exact differences, forgetting, identity, dependencies, speed."""

import os
import sqlite3
import stat
import sys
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
    resolved = Sighting(
        at + timedelta(hours=2),
        "probe2.json",
        "198.51.100.14",
        443,
        "tcp",
        "tls",
        None,
        ("files.example",),
        "unknown",
        "no_answer",
    )
    day = at + timedelta(days=1)
    with Twin(tmp_path / "t.db") as twin:
        twin.add([unresolved, seen])
        # A client's SNI is a label, never proof: anyone can send any name.
        assert len([m for m in twin.machines(day, MONTH) if "files.example" in m.names]) == 2
        twin.add([resolved])  # the probe resolved the name to that address itself
        rows = [m for m in twin.machines(day, MONTH) if "files.example" in m.names]
        services = twin.snapshot(day, MONTH).services
    assert len(rows) == 1
    assert rows[0].addresses == ("198.51.100.14",)
    assert len(services) == 1  # the name-only service merged into the address's one
    assert next(iter(services.values())).state == "unknown"  # the probe's doubt still counts


def test_a_client_cannot_rename_a_server(tmp_path: Path) -> None:
    at = datetime(2026, 10, 2, tzinfo=UTC)

    def hello(client: str | None, name: str, n: int) -> Sighting:
        return Sighting(
            at + timedelta(minutes=n),
            "c",
            "198.51.100.14",
            443,
            "tcp",
            "tls",
            client,
            (name,),
            "classical",
            "server",
        )

    with Twin(tmp_path / "t.db") as twin:
        twin.add([hello(None, "files.example", 0), hello("192.0.2.9", "aaa-harmless.example", 1)])
        labels = [m.label for m in twin.machines(at + timedelta(days=1), MONTH)]
    assert "files.example" in labels
    assert "aaa-harmless.example" not in labels


def test_one_classical_connection_keeps_a_service_classical(tmp_path: Path) -> None:
    """Even if the same client later connects with post-quantum, or another name is pq."""
    at = datetime(2026, 10, 2, tzinfo=UTC)

    def hello(n: int, state: str, client: str | None = "192.0.2.10") -> Sighting:
        return Sighting(
            at + timedelta(minutes=n),
            f"s{n}",
            "198.51.100.20",
            443,
            "tcp",
            "tls",
            client,
            (f"n{n}.example",),
            state,
            "ok" if state == "pq" else "server",
        )

    for order in (
        [hello(0, "classical"), hello(1, "pq")],
        [hello(0, "pq"), hello(1, "classical")],
        [hello(0, "classical", None), hello(1, "pq", None)],
    ):
        path = tmp_path / f"{len(list(tmp_path.iterdir()))}.db"
        with Twin(path) as twin:
            twin.add(order)
            (view,) = twin.snapshot(at + timedelta(days=1), MONTH).services.values()
            (facts,) = twin.facts(at + timedelta(days=1), MONTH)
        assert view.state == "classical"
        assert facts.state == "classical"
    with Twin(path) as twin:  # forgotten once out of the window: then pq shows
        later = at + timedelta(days=40)
        twin.add([Sighting(later, "s9", "198.51.100.20", 443, "tcp", "tls", None, (), "pq", "ok")])
        (view,) = twin.snapshot(later, MONTH).services.values()
    assert view.state == "pq"


def test_importing_again_with_other_aliases_adds_nothing(tmp_path: Path) -> None:
    sources = [EXAMPLES / "office.pcapng", EXAMPLES / "probe.json"]
    path = tmp_path / "t.db"
    with Twin(path) as twin:
        twin.add(sightings(sources))
        counts = twin.counts()
    aliases = parse_aliases('[[machine]]\nname = "x"\nnames = ["intranet.example"]\n')
    with Twin(path, aliases) as twin:
        assert twin.add(sightings(sources)).new == 0
        assert twin.counts() == counts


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
    assert {"a.example (name only)", "b.example (name only)"} <= labels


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
    """10,000 links, each seen ten times in a month, then half of them again later."""
    at = datetime(2026, 10, 2, tzinfo=UTC)

    def month(start: datetime, state: str, step: int) -> list[Sighting]:
        return [
            Sighting(
                start + timedelta(hours=3 * k, seconds=n),
                f"week{k}.pcapng",
                f"198.51.100.{n % 100}",
                443,
                "tcp",
                "tls",
                f"2001:db8::{n:x}",
                (),
                state,
                "ok" if state == "pq" else "server",
                "X25519MLKEM768" if state == "pq" else "x25519",
                "TLS 1.3",
            )
            for k in range(10)
            for n in range(0, 10_000, step)
        ]

    with Twin(tmp_path / "big.db") as twin:
        twin.add(month(at, "classical", 1))
        twin.add(month(at + timedelta(days=40), "pq", 2))
        assert twin.counts()["links"] == 10_000
        end = at + timedelta(days=41)
        service = twin.find("198.51.100.7:443")[0]
        questions: dict[str, Callable[[], object]] = {
            "depends": lambda: twin.dependents(service, end, MONTH),
            "changes": lambda: differences(
                twin.snapshot(at + timedelta(days=2), MONTH), twin.snapshot(end, MONTH)
            ),
            "show": lambda: (twin.snapshot(end, MONTH), twin.machines(end, MONTH)),
            "priorities": lambda: twin.facts(end, MONTH),
            "machines": lambda: twin.machines(end, MONTH),
        }
        # 200 ms on an ordinary computer (about 50 ms on the one this was written on).
        # GitHub's shared macOS runners are several times slower and their speed
        # varies a lot from run to run, so there the limit is 600 ms (decision 49).
        limit = 0.6 if os.environ.get("CI") and sys.platform == "darwin" else 0.2
        for name, ask in questions.items():
            ask()  # warm the page cache
            # The best of five: what the query costs, not what else the machine was doing.
            took = min(_timed(ask) for _ in range(5))
            assert took < limit, f"{name} took {took:.3f} s"


def test_named_machines_behind_a_shared_address_stay_apart(tmp_path: Path) -> None:
    aliases = parse_aliases(
        'shared = ["203.0.113.5"]\n'
        '[[machine]]\nname = "a"\naddresses = ["203.0.113.5"]\nnames = ["a.example"]\n'
        '[[machine]]\nname = "b"\naddresses = ["203.0.113.5"]\nnames = ["b.example"]\n'
    )
    at = datetime(2026, 10, 2, tzinfo=UTC)

    def hello(n: int, name: str, state: str) -> Sighting:
        return Sighting(
            at + timedelta(minutes=n),
            "c",
            "203.0.113.5",
            443,
            "tcp",
            "tls",
            "192.0.2.1",
            (name,),
            state,
            "server",
        )

    with Twin(tmp_path / "t.db", aliases) as twin:
        stats = twin.add([hello(0, "a.example", "classical"), hello(1, "b.example", "pq")])
        rows = {m.label: m for m in twin.machines(at + timedelta(days=1), MONTH)}
        services = twin.snapshot(at + timedelta(days=1), MONTH).services
    assert rows["a"].names == ("a.example",)
    assert rows["b"].names == ("b.example",)
    assert {v.machine: v.state for v in services.values()} == {"a": "classical", "b": "pq"}
    assert stats.warnings == []


def test_the_example_alias_file_fits_the_example_office(tmp_path: Path) -> None:
    aliases = parse_aliases((EXAMPLES / "aliases.toml").read_text(encoding="utf-8"))
    with Twin(tmp_path / "t.db", aliases) as twin:
        stats = twin.add(sightings([EXAMPLES / "office.pcapng", EXAMPLES / "probe.json"]))
        at = twin.latest()
        assert at is not None
        rows = {m.label: m for m in twin.machines(at, MONTH)}
        facts = {f.subject: f for f in twin.facts(at, MONTH)}
    assert stats.warnings == []
    assert rows["payroll"].names == ("payroll.example",)
    assert rows["mail"].names == ("mail.example",)
    assert facts["payroll TLS 443/tcp"].secrecy_years == 25
    assert facts["partner.example TLS 443/tcp"].profiles == frozenset({"internet"})


def test_a_client_cannot_put_a_server_into_an_alias_machine(tmp_path: Path) -> None:
    """A classical payroll must not turn pq because a client sent its name to another address."""
    aliases = parse_aliases(
        '[[machine]]\nname = "payroll"\naddresses = ["198.51.100.12"]\n'
        'names = ["payroll.example"]\n'
    )
    oct1, nov15 = datetime(2026, 10, 1, tzinfo=UTC), datetime(2026, 11, 15, tzinfo=UTC)
    real = Sighting(
        oct1,
        "a",
        "198.51.100.12",
        443,
        "tcp",
        "tls",
        "192.0.2.1",
        ("payroll.example",),
        "classical",
        "server",
    )
    other = Sighting(
        nov15,
        "b",
        "198.51.100.99",
        443,
        "tcp",
        "tls",
        "192.0.2.66",
        ("payroll.example",),
        "pq",
        "ok",
    )
    with Twin(tmp_path / "t.db", aliases) as twin:
        stats = twin.add([real, other])
        rows = {m.key: m for m in twin.machines(datetime(2026, 11, 20, tzinfo=UTC), MONTH)}
    assert rows["alias:payroll"].addresses == ("198.51.100.12",)
    assert "ip:198.51.100.99" in rows
    assert any("payroll" in w for w in stats.warnings)


def test_import_order_does_not_change_who_is_who(tmp_path: Path) -> None:
    at = datetime(2026, 10, 2, tzinfo=UTC)
    captured = Sighting(
        at, "c", "198.51.100.14", 443, "tcp", "tls", "192.0.2.15", ("files.example",), "pq", "ok"
    )
    unresolved = Sighting(
        at + timedelta(hours=1),
        "p",
        "files.example",
        443,
        "tcp",
        "tls",
        None,
        ("files.example",),
        "unknown",
        "unresolved",
    )
    nat = Sighting(
        at + timedelta(hours=2),
        "n",
        "203.0.113.5",
        443,
        "tcp",
        "tls",
        "192.0.2.15",
        ("files.example",),
        "pq",
        "ok",
    )
    aliases = parse_aliases('shared = ["203.0.113.5"]')
    keys = []
    for n, order in enumerate([[captured, unresolved, nat], [nat, unresolved, captured]]):
        with Twin(tmp_path / f"{n}.db", aliases) as twin:
            twin.add(order)
            keys.append(sorted(m.key for m in twin.machines(at + timedelta(days=1), MONTH)))
    assert keys[0] == keys[1]
    assert "ip:198.51.100.14" in keys[0]  # a client's SNI merged nothing into it
    assert "name:files.example" in keys[0]
    labels = []
    for n in range(2):
        with Twin(tmp_path / f"{n}.db", aliases) as twin:
            labels.append(sorted(m.label for m in twin.machines(at + timedelta(days=1), MONTH)))
    assert labels[0] == labels[1]
    assert len(labels[0]) == len(set(labels[0]))  # two machines never look like one
    assert "files.example (name only)" in labels[0]


def test_a_shared_address_belongs_to_no_machine(tmp_path: Path) -> None:
    aliases = parse_aliases(
        'shared = ["203.0.113.5"]\n'
        '[[machine]]\nname = "a"\naddresses = ["203.0.113.5"]\nnames = ["a.example"]\n'
    )
    at = datetime(2026, 10, 2, tzinfo=UTC)
    with Twin(tmp_path / "t.db", aliases) as twin:
        twin.add(
            [
                Sighting(
                    at,
                    "c",
                    "203.0.113.5",
                    443,
                    "tcp",
                    "tls",
                    "192.0.2.1",
                    ("a.example",),
                    "classical",
                    "server",
                )
            ]
        )
        (row,) = [m for m in twin.machines(at, MONTH) if m.label == "a"]
    assert row.addresses == ()


def _timed(ask: Callable[[], object]) -> float:
    start = time.perf_counter()
    ask()
    return time.perf_counter() - start


def test_the_200_machine_bank_simulates_in_under_5_seconds(tmp_path: Path) -> None:
    from twinlock.core.links import default_links
    from twinlock.core.simulate import PRESETS, what_if

    with Twin(tmp_path / "bank.db", parse_aliases(bench.ALIASES)) as twin:
        for month in (1, 2):
            twin.add(bench.generate(month))
        snap = twin.snapshot(bench.end_of(2), MONTH)
        kinds = twin.kinds()
    assert len(snap.machines) >= 195  # 201 machines, three of them gone by November
    links = default_links()
    for change in PRESETS.values():
        start = time.perf_counter()
        results = what_if(snap, kinds, links, change)
        took = time.perf_counter() - start
        assert len(results) == len(snap.links)
        assert took < 5, f"{change.name}: {took:.2f} s"
