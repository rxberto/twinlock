"""scripts/repo_status.py keeps the README status table in step with docs/plan/ESTADO.md."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def repo_copy(tmp_path: Path) -> Path:
    """A throwaway copy with just the files the script touches."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "docs" / "plan").mkdir(parents=True)
    shutil.copy(ROOT / "scripts" / "repo_status.py", tmp_path / "scripts")
    shutil.copy(ROOT / "docs" / "plan" / "ESTADO.md", tmp_path / "docs" / "plan")
    shutil.copy(ROOT / "README.md", tmp_path)
    shutil.copy(ROOT / "README.es.md", tmp_path)
    return tmp_path


def run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(repo / "scripts" / "repo_status.py"), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_committed_readme_is_up_to_date(repo_copy: Path) -> None:
    assert run(repo_copy, "--check").returncode == 0


@pytest.mark.parametrize("readme", ["README.md", "README.es.md"])
def test_check_fails_when_table_is_edited_by_hand(repo_copy: Path, readme: str) -> None:
    path = repo_copy / readme
    text = path.read_text(encoding="utf-8")
    row = next(line for line in text.splitlines() if line.startswith("| 0.3.0 |"))
    by_hand = row.rsplit("|", 2)[0] + "| edited by hand |"
    path.write_text(text.replace(row, by_hand, 1), encoding="utf-8")

    result = run(repo_copy, "--check")

    assert result.returncode != 0
    assert "out of date" in result.stderr
    assert readme in result.stderr


def test_rewrite_follows_estado(repo_copy: Path) -> None:
    estado = repo_copy / "docs" / "plan" / "ESTADO.md"
    text = estado.read_text(encoding="utf-8")
    lines = [
        line.replace(line.split("|")[4], " hecha ") if line.startswith("| 9 |") else line
        for line in text.splitlines()
    ]
    estado.write_text("\n".join(lines) + "\n", encoding="utf-8")
    done = sum(1 for line in lines if line.startswith("| ") and "| hecha |" in line)

    assert run(repo_copy, "--check").returncode != 0
    assert run(repo_copy).returncode == 0
    assert run(repo_copy, "--check").returncode == 0
    assert "| 1.0.0 | Launch | **Done** |" in (repo_copy / "README.md").read_text(encoding="utf-8")
    spanish = (repo_copy / "README.es.md").read_text(encoding="utf-8")
    assert "| 1.0.0 | Lanzamiento | **Hecha** |" in spanish
    assert f"**{done} de 9 fases hechas.**" in spanish


def test_unknown_state_is_rejected(repo_copy: Path) -> None:
    estado = repo_copy / "docs" / "plan" / "ESTADO.md"
    text = estado.read_text(encoding="utf-8")
    # Any phase row will do: by the last phase none is "pendiente" any more.
    changed = re.sub(r"^(\| 9 \| [^|]+\| [^|]+\| )[^|]+\|", r"\1casi |", text, count=1, flags=re.M)
    assert changed != text
    estado.write_text(changed, encoding="utf-8")
    result = run(repo_copy, "--check")
    assert result.returncode != 0
    assert "estado desconocido" in result.stderr


def test_markers_in_wrong_order_are_rejected_without_writing(repo_copy: Path) -> None:
    readme = repo_copy / "README.md"
    text = readme.read_text(encoding="utf-8")
    start, end = "<!-- status:start -->", "<!-- status:end -->"
    swapped = text.replace(start, "@@START@@").replace(end, start).replace("@@START@@", end)
    readme.write_text(swapped, encoding="utf-8")

    result = run(repo_copy)

    assert result.returncode != 0
    assert readme.read_text(encoding="utf-8") == swapped


def test_misspelt_option_does_not_rewrite(repo_copy: Path) -> None:
    readme = repo_copy / "README.md"
    original = readme.read_text(encoding="utf-8")
    readme.write_text(original.replace("| Planned |", "| **Done** |", 1), encoding="utf-8")

    result = run(repo_copy, "--chek")

    assert result.returncode != 0
    assert "Usage" in result.stderr
    assert "| **Done** |" in readme.read_text(encoding="utf-8")


def test_row_with_wrong_column_count_is_rejected(repo_copy: Path) -> None:
    estado = repo_copy / "docs" / "plan" / "ESTADO.md"
    text = estado.read_text(encoding="utf-8")
    estado.write_text(text.replace("| 0.2.0 |", "| 0.2.0 | extra |", 1), encoding="utf-8")

    result = run(repo_copy, "--check")

    assert result.returncode != 0
    assert "5 columnas" in result.stderr
