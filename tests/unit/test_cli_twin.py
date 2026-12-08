"""`twinlock twin` from the command line."""

import json
from pathlib import Path

import pytest
from support.scenarios import EXAMPLES

from twinlock.cli import main


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = main(list(args))
    out, err = capsys.readouterr()
    return code, out, err


@pytest.fixture
def bank(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> str:
    db = str(tmp_path / "bank.db")
    code, out, _ = run(capsys, "twin", "bench", "--db", db)
    assert code == 0
    assert "201 machines" in out
    return db


def test_changes(capsys: pytest.CaptureFixture[str], bank: str) -> None:
    code, out, _ = run(
        capsys, "twin", "changes", "--db", bank, "--from", "2026-10-31", "--to", "2026-11-30"
    )
    assert code == 0
    assert "11 changes" in out
    assert "state changed: mail.example TLS 993/tcp: classical -> pq" in out


def test_show_depends_priorities(capsys: pytest.CaptureFixture[str], bank: str) -> None:
    code, out, _ = run(capsys, "twin", "show", "--db", bank)
    assert code == 0
    assert "198 active machines, 3 inactive" in out
    code, out, _ = run(capsys, "twin", "depends", "--db", bank, "atm-switch.example")
    assert code == 0
    assert out.startswith("57 machines depend on")
    code, out, _ = run(capsys, "twin", "priorities", "--db", bank, "--top", "2")
    assert code == 0
    assert " 1. atm-switch.example TLS 443/tcp: 12.5" in out
    assert "years the data must stay secret" in out


def test_weights_change_the_order(
    capsys: pytest.CaptureFixture[str], bank: str, tmp_path: Path
) -> None:
    weights = tmp_path / "weights.toml"
    weights.write_text(
        "[exposure]\nsatellite = 0.1\niot_satellite = 0.1\n4g = 0.1\n", encoding="utf-8"
    )
    _, out, _ = run(capsys, "twin", "priorities", "--db", bank, "--weights", str(weights))
    assert " 1. atm-switch.example" not in out
    assert str(weights) in out


def test_import_twice(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    db = str(tmp_path / "t.db")
    sources = [str(EXAMPLES / "office.pcapng"), str(EXAMPLES / "probe.json")]
    _, first, _ = run(capsys, "twin", "import", *sources, "--db", db)
    _, again, _ = run(capsys, "twin", "import", *sources, "--db", db)
    assert "9 handshakes read, 9 new." in first
    assert "9 handshakes read, 0 new." in again


def test_errors_are_explained(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    code, _, err = run(capsys, "twin", "show", "--db", str(tmp_path / "missing.db"))
    assert code == 2
    assert "does not exist" in err
    aliases = tmp_path / "aliases.toml"
    aliases.write_text("[[machine]]\n", encoding="utf-8")
    code, _, err = run(
        capsys,
        "twin",
        "import",
        str(EXAMPLES / "office.pcapng"),
        "--db",
        str(tmp_path / "t.db"),
        "--aliases",
        str(aliases),
    )
    assert code == 2
    assert "needs a name" in err
    old_probe = tmp_path / "old.json"
    text = (EXAMPLES / "probe.json").read_text(encoding="utf-8")
    old_probe.write_text(text.replace('"generated"', '"made"'), encoding="utf-8")
    code, _, err = run(capsys, "twin", "import", str(old_probe), "--db", str(tmp_path / "t.db"))
    assert code == 2
    assert "--at" in err
    code, _, _ = run(
        capsys,
        "twin",
        "import",
        str(old_probe),
        "--db",
        str(tmp_path / "t.db"),
        "--at",
        "2026-12-01",
    )
    assert code == 0
    with pytest.raises(SystemExit):
        main(["twin", "changes", "--db", "x.db", "--from", "yesterday"])


def test_names_from_the_network_are_escaped(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    from datetime import UTC, datetime

    from twinlock.adapters.store.twin_db import Twin
    from twinlock.core.twin import Sighting

    db = tmp_path / "t.db"
    with Twin(db) as twin:
        twin.add(
            [
                Sighting(
                    datetime(2026, 10, 2, tzinfo=UTC),
                    "c",
                    "198.51.100.1",
                    443,
                    "tcp",
                    "tls",
                    "192.0.2.1",
                    ("evil\x1b[2J.example",),
                    "classical",
                    "server",
                )
            ]
        )
    for command in ("show", "priorities"):
        _, out, _ = run(capsys, "twin", command, "--db", str(db))
        assert "\x1b" not in out
        assert "evil\\x1b[2J.example" in out


def test_a_failed_import_leaves_no_twin(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{}", encoding="utf-8")
    db = tmp_path / "t.db"
    code, _, err = run(
        capsys, "twin", "import", str(EXAMPLES / "office.pcapng"), str(bad), "--db", str(db)
    )
    assert code == 2
    assert err.startswith("twinlock:")
    assert not db.exists()


def test_a_foreign_sqlite_file_is_explained(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    import sqlite3

    db = tmp_path / "other.db"
    with sqlite3.connect(db) as other:
        other.execute("CREATE TABLE notes (text TEXT)")
        other.execute("PRAGMA user_version = 2")
    other.close()
    code, _, err = run(capsys, "twin", "show", "--db", str(db))
    assert code == 2
    assert "not a Twinlock twin" in err


def test_show_says_where_numbers_come_from(capsys: pytest.CaptureFixture[str], bank: str) -> None:
    _, out, _ = run(capsys, "twin", "show", "--db", bank)
    assert "assumed: forget.after_days, default weights" in out
    assert "Measured, from the sightings:" in out


def test_simulate_the_bank(capsys: pytest.CaptureFixture[str], bank: str) -> None:
    code, out, _ = run(capsys, "simulate", "--db", bank, "--change", "hybrid-mldsa87-full",
                       "--client-cert")  # fmt: skip
    assert code == 0
    assert "7 break" in out
    assert "BREAKS       7  iot_satellite" in out
    code, out, _ = run(capsys, "simulate", "--db", bank, "--json")
    data = json.loads(out)
    assert sum(data["counts"].values()) == sum(c["links"] for c in data["cases"])


def test_simulate_one_link_lists_where_each_input_comes_from(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, out, _ = run(capsys, "simulate", "--profile", "geo", "--change", "hybrid-mldsa65")
    assert code == 0
    assert "rtt_ms = 680 (measured: R11" in out
    assert "loss = 0.005 (assumed)" in out
    assert "(modelled)" in out


def test_simulate_refuses_a_links_file_without_origins(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    bad = tmp_path / "links.toml"
    bad.write_text("[profile.x]\nrtt_ms = 5\n", encoding="utf-8")
    code, _, err = run(capsys, "simulate", "--profile", "x", "--links", str(bad))
    assert code == 2
    assert "links.toml" in err


def test_the_example_links_file_is_the_default() -> None:
    from twinlock.core.links import DEFAULT_LINKS

    example = Path(__file__).resolve().parents[2] / "examples" / "links.toml"
    assert example.read_text(encoding="utf-8") == DEFAULT_LINKS


def test_plan_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from twinlock import bench
    from twinlock.adapters.store.twin_db import Twin
    from twinlock.core.twin import parse_aliases

    db = tmp_path / "bank.db"
    with Twin(db, parse_aliases(bench.ALIASES)) as twin:
        twin.add(bench.generate(1))
    aliases = tmp_path / "a.toml"
    aliases.write_text(bench.ALIASES)
    assert main(["plan", "--db", str(db), "--aliases", str(aliases), "--budget", "3"]) == 0
    out = capsys.readouterr().out
    assert "Wave 1" in out
    assert "SERVER" in out
    assert main(["plan", "--db", str(db), "--budget", "0"]) == 2
    assert main(["plan", "--db", str(tmp_path / "none.db")]) == 2


def test_demo_serves_the_example_bank_on_this_machine_only(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from twinlock import twin_cli
    from twinlock.adapters import api
    from twinlock.adapters.store.twin_db import Twin

    (tmp_path / "ui").mkdir()
    (tmp_path / "ui" / "index.html").write_text("<!doctype html>", encoding="utf-8")
    monkeypatch.setattr(twin_cli, "UI_STATIC", tmp_path / "ui")
    seen: dict[str, object] = {}

    def fake_serve(db: Path, aliases: object, weights: object, port: int, **kw: object) -> None:
        with Twin(db) as twin:
            seen["counts"] = twin.counts()
        seen.update(port=port, aliases=aliases, **kw)

    monkeypatch.setattr(api, "serve", fake_serve)
    code, out, _ = run(capsys, "demo", "--no-browser", "--port", "8799")
    assert code == 0
    counts = seen["counts"]
    assert isinstance(counts, dict)
    assert counts["machines"] == 201
    assert seen["port"] == 8799
    assert seen["browser"] is False
    assert seen["chat"] is None  # the demo never talks to an AI
    assert seen["aliases"] is not None  # names, not bare addresses
    assert "example bank" in out.lower()
    assert "Try:" not in out  # its folder is gone when the demo stops


def test_demo_without_the_built_interface_says_what_to_do(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from twinlock import twin_cli

    monkeypatch.setattr(twin_cli, "UI_STATIC", tmp_path / "missing")
    code, _, err = run(capsys, "demo", "--no-browser")
    assert code != 0
    assert "make web" in err
