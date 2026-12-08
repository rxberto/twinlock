"""`twinlock probe` refuses, and says why, before anything is sent."""

from pathlib import Path

import pytest

from twinlock.cli import main


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = main(["probe", *args])
    out = capsys.readouterr()
    return code, out.out, out.err


def targets(tmp_path: Path, text: str) -> str:
    path = tmp_path / "targets.toml"
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_without_a_list_nothing_is_probed(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run(capsys)
    assert code == 2
    assert out == ""
    assert "only contacts hosts you list" in err


def test_a_slash_16_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _, err = run(
        capsys, "--targets", targets(tmp_path, '[[target]]\nnetwork = "10.0.0.0/16"\n')
    )
    assert code == 2
    assert "65,536 addresses" in err
    assert "/24" in err


def test_a_host_outside_the_list_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = targets(tmp_path, '[[target]]\nhost = "intranet.example"\n')
    code, _, err = run(capsys, "--targets", path, "--only", "other.example")
    assert code == 2
    assert "not in the targets file" in err


def test_dry_run_lists_without_sending(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = targets(tmp_path, '[[target]]\nnetwork = "192.0.2.0/30"\nports = [443, 8443]\n')
    code, out, _ = run(capsys, "--targets", path, "--dry-run", "--repeat", "1")
    assert code == 0
    assert "nothing will be sent" in out
    assert "192.0.2.1:443" in out
    assert "192.0.2.2:8443" in out
    assert "192.0.2.0:" not in out
    assert "192.0.2.3:" not in out
    assert "4 endpoint(s), 4 connections each" in " ".join(out.split())


def test_missing_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _, err = run(capsys, "--targets", str(tmp_path / "nope.toml"))
    assert code == 2
    assert "cannot read" in err


def test_repeat_is_bounded(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["probe", "--repeat", "50"])
