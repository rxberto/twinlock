"""A twin made by an earlier schema opens with this version, without losing data."""

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from twinlock.adapters.store.migrations import MIGRATIONS
from twinlock.adapters.store.twin_db import Twin, TwinError

V1 = Path(__file__).parent / "data" / "twin-v1.sql"
AT = datetime(2026, 10, 31, tzinfo=UTC)
MONTH = timedelta(days=30)


def old_twin(tmp_path: Path) -> Path:
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.executescript(V1.read_text(encoding="utf-8"))
    return path


def test_a_version_1_twin_opens_and_keeps_its_data(tmp_path: Path) -> None:
    path = old_twin(tmp_path)
    with Twin(path) as twin:
        assert twin.version == len(MIGRATIONS)
        assert twin.counts()["observations"] == 2
        snap = twin.snapshot(AT, MONTH)
        states = {v.name: v.state for v in snap.services.values()}
        assert states == {
            "intranet.example TLS 443/tcp": "pq",
            "mail.example TLS 993/tcp": "classical",
        }
        assert ("ip:192.0.2.15", ("ip:198.51.100.11", 993, "tcp", "tls")) in snap.links
    with sqlite3.connect(path) as db:  # the new column got its default
        assert db.execute("SELECT DISTINCT profile FROM links").fetchall() == [("unknown",)]


def test_opening_twice_migrates_once(tmp_path: Path) -> None:
    path = old_twin(tmp_path)
    Twin(path).close()
    with Twin(path) as twin:
        assert twin.counts()["observations"] == 2


@pytest.mark.parametrize("version", range(len(MIGRATIONS)))
def test_every_earlier_schema_upgrades(tmp_path: Path, version: int) -> None:
    path = tmp_path / "twin.db"
    with sqlite3.connect(path) as db:
        for script in MIGRATIONS[:version]:
            db.executescript(script)
        db.execute(f"PRAGMA user_version = {version}")
    with Twin(path) as twin:
        assert twin.version == len(MIGRATIONS)


def test_a_newer_twin_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "new.db"
    with sqlite3.connect(path) as db:
        db.execute(f"PRAGMA user_version = {len(MIGRATIONS) + 1}")
    with pytest.raises(TwinError, match="newer Twinlock"):
        Twin(path)


def test_another_sqlite_file_is_left_alone(tmp_path: Path) -> None:
    path = tmp_path / "other.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE notes (text TEXT)")
    with pytest.raises(TwinError, match="not a Twinlock twin"):
        Twin(path)
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (0,)


def test_a_file_that_is_not_sqlite_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "capture.db"
    path.write_bytes(b"not a database at all" * 100)
    with pytest.raises(TwinError):
        Twin(path)


def test_a_twin_file_from_elsewhere_is_not_trusted(tmp_path: Path) -> None:
    with Twin(tmp_path / "t.db") as twin:
        assert twin.db.getconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE)
        assert not twin.db.getconfig(sqlite3.SQLITE_DBCONFIG_TRUSTED_SCHEMA)
        twin.db.execute("PRAGMA writable_schema = ON")  # ignored in defensive mode
        with pytest.raises(sqlite3.OperationalError):
            twin.db.execute("UPDATE sqlite_master SET sql = '' WHERE name = 'machines'")
