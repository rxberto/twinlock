"""The `twinlock` command. Expected values come from pyproject.toml, not from the package."""

import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from twinlock.cli import main

ROOT = Path(__file__).resolve().parent.parent
DECLARED_VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
    "version"
]


def test_version_flag_prints_declared_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out == f"{DECLARED_VERSION}\n"


def test_help_describes_the_tool(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])
    assert exit_info.value.code == 0
    out = capsys.readouterr().out
    assert out.startswith("usage: twinlock")
    assert "post-quantum" in out
    assert "--version" in out


def test_no_arguments_shows_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert "usage: twinlock" in capsys.readouterr().out


def test_unknown_option_fails(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--no-such-option"])
    assert exit_info.value.code == 2
    assert "unrecognized arguments" in capsys.readouterr().err


def test_runs_as_module() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "twinlock", "--version"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == DECLARED_VERSION
