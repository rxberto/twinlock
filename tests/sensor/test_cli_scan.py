"""`twinlock scan`: the table people read and the JSON programs read."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import FIXTURES

from twinlock.cli import main

DEMO = FIXTURES / "demo.pcapng"


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = main(["scan", *args])
    out = capsys.readouterr()
    return code, out.out, out.err


def test_table_fits_80_columns_and_ends_with_a_summary(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, str(DEMO))
    assert code == 0
    lines = out.splitlines()
    assert max(len(line) for line in lines) <= 80
    assert lines[0].split() == ["STATE", "SERVER", "NAME", "KEY", "EXCHANGE"]
    assert "7 connections: 2 post-quantum, 4 classical, 1 unknown." in out
    assert "intranet.example" in out


def test_terminal_escape_codes_in_a_server_name_are_neutralised(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _, out, _ = run(capsys, str(FIXTURES / "tls_sni_control_chars.pcap"))
    assert "\x1b" not in out
    assert "evil\\x1b[2J" in out


def test_json_has_a_versioned_schema(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, str(DEMO), "--json")
    assert code == 0
    doc = json.loads(out)
    schema = json.loads(
        (Path(__file__).resolve().parents[2] / "docs" / "schema" / "scan-v1.json").read_text()
    )
    assert doc["schema_version"] == 1
    assert set(doc) == set(schema["required"])
    assert set(doc["connections"][0]) == set(
        schema["properties"]["connections"]["items"]["required"]
    )
    assert doc["summary"] == {"connections": 7, "pq": 2, "classical": 4, "unknown": 1}


def test_json_escapes_control_characters(capsys: pytest.CaptureFixture[str]) -> None:
    _, out, _ = run(capsys, str(FIXTURES / "tls_sni_control_chars.pcap"), "--json")
    assert "\x1b" not in out
    assert json.loads(out)["connections"][0]["sni"].startswith("evil\x1b")


def test_cut_capture_is_reported(capsys: pytest.CaptureFixture[str]) -> None:
    _, out, _ = run(capsys, str(FIXTURES / "capture_truncated.pcap"))
    assert "cut short" in out


def test_not_a_capture(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    junk = tmp_path / "notes.txt"
    junk.write_text("hello")
    code, _, err = run(capsys, str(junk))
    assert code == 1
    assert "not a pcap or pcapng file" in err


def test_missing_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _, err = run(capsys, str(tmp_path / "nope.pcap"))
    assert code == 1
    assert err.startswith("twinlock:")


def test_make_demo_shows_the_example_table() -> None:
    out = subprocess.run(
        [sys.executable, "-m", "twinlock", "scan", str(DEMO)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "mlkem768x25519-sha256" in out
