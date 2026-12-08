"""Building the wheel: what `pip install twinlock` would get. Slow, so only in `make test-all`."""

import os
import shutil
import subprocess
import tomllib
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]


@pytest.mark.slow
def test_wheel_has_version_licence_and_command(tmp_path: Path) -> None:
    # `uv run` sets UV; on a fresh machine uv lives in ~/.local/bin, often not on PATH yet.
    uv = os.environ.get("UV") or shutil.which("uv")
    assert uv, "uv is needed to build the wheel"
    subprocess.run(
        [uv, "build", "--wheel", "--quiet", "--out-dir", str(tmp_path), str(ROOT)], check=True
    )
    (wheel,) = tmp_path.glob("*.whl")
    assert wheel.name.startswith(f"twinlock-{PROJECT['version']}-")

    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        dist_info = f"twinlock-{PROJECT['version']}.dist-info"
        metadata = archive.read(f"{dist_info}/METADATA").decode()
        entry_points = archive.read(f"{dist_info}/entry_points.txt").decode()

    assert "twinlock/py.typed" in names
    assert f"{dist_info}/licenses/LICENSE" in names
    assert "License-Expression: Apache-2.0" in metadata
    assert "twinlock = twinlock.cli:main" in entry_points
