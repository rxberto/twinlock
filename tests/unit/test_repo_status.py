"""scripts/repo_status.py keeps the README status table in step with docs/plan/ESTADO.md."""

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
    """Change phase 9 to another state; both READMEs follow after a rewrite."""
    estado = repo_copy / "docs" / "plan" / "ESTADO.md"
    text = estado.read_text(encoding="utf-8")
    row = next(line for line in text.splitlines() if line.startswith("| 9 |"))
    now = row.split("|")[4].strip()
    new_state, english, spanish_label = (
        ("en curso", "In progress", "En curso") if now == "hecha" else ("hecha", "Done", "Hecha")
    )
    lines = [
        line.replace(line.split("|")[4], f" {new_state} ") if line.startswith("| 9 |") else line
        for line in text.splitlines()
    ]
    estado.write_text("\n".join(lines) + "\n", encoding="utf-8")
    done = sum(1 for line in lines if line.startswith("| ") and "| hecha |" in line)

    assert run(repo_copy, "--check").returncode != 0
    assert run(repo_copy).returncode == 0
    assert run(repo_copy, "--check").returncode == 0
    english_readme = (repo_copy / "README.md").read_text(encoding="utf-8")
    assert f"| 1.0.0 | Launch | **{english}** |" in english_readme
    spanish = (repo_copy / "README.es.md").read_text(encoding="utf-8")
    assert f"| 1.0.0 | Lanzamiento | **{spanish_label}** |" in spanish
    assert f"**{done} de 9 fases hechas.**" in spanish
