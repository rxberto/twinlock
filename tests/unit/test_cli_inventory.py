"""`twinlock report` and `twinlock cbom` from the command line."""

import json
import stat
from pathlib import Path

import pytest
from support.probes import intranet_probe
from support.scenarios import EXAMPLES

from twinlock.adapters.probe.output import to_json
from twinlock.cli import main

OFFICE = str(EXAMPLES / "office.pcapng")


@pytest.fixture
def probe_file(tmp_path: Path) -> str:
    path = tmp_path / "probe.json"
    path.write_text(to_json([intranet_probe()]), encoding="utf-8")
    return str(path)


def test_report_html_to_a_private_file(tmp_path: Path, probe_file: str) -> None:
    out = tmp_path / "informe.html"
    assert main(["report", OFFICE, probe_file, "-o", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert text.startswith("<!DOCTYPE html>")
    assert "Inventario criptográfico" in text
    assert stat.S_IMODE(out.stat().st_mode) == 0o600


def test_report_markdown_from_the_extension(tmp_path: Path) -> None:
    out = tmp_path / "informe.md"
    assert main(["report", OFFICE, "-o", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("# Inventario criptográfico")


def test_report_to_the_terminal(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["report", OFFICE, "--format", "md"]) == 0
    assert "## Las cinco más urgentes" in capsys.readouterr().out


def test_cbom(capsys: pytest.CaptureFixture[str], probe_file: str) -> None:
    assert main(["cbom", OFFICE, probe_file]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["bomFormat"] == "CycloneDX"
    assert doc["specVersion"] == "1.6"


def test_a_bad_source_is_named(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "broken.json"
    bad.write_text("{", encoding="utf-8")
    assert main(["report", str(bad)]) == 1
    assert "broken.json" in capsys.readouterr().err


def test_only_spanish_for_now(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["report", OFFICE, "--lang", "en"])
