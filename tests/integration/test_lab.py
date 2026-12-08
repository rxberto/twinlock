"""The simulator against the lab: real TLS connections through Linux netem.

The recorded exam (docs/simulator/lab.json) is checked on every run. The live
lab needs Docker and TWINLOCK_LAB=1 (the CI's "simulator lab" job sets it);
without them those tests show as skipped, never as passed.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from twinlock.core import simulate as sim
from twinlock.core.links import Profile, Value

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "docs" / "simulator" / "lab.json"
LIMIT = 0.15


def _modelled(run: dict) -> float:  # type: ignore[type-arg]
    link = run["link"]
    fields = ("rtt_ms", "down_mbps", "up_mbps", "loss", "mtu")
    profile = Profile(run["profile"], "", **{k: Value(float(link[k]), "assumed") for k in fields})
    kem, sig, chain, cc = run["spec"].split(":")
    return sim.simulate(profile, sim.Change(kem, sig, chain, cc == "yes"), timeout_s=60).median_ms


def _exam(lab: dict) -> list[dict]:  # type: ignore[type-arg]
    """Every exam run; any failed connection fails the test (nothing is left out quietly)."""
    runs = [r for r in lab["runs"] if r["set"] == "exam"]
    for r in runs:
        assert r["failures"] == 0, f"{r['profile']} {r['change']}: {r['failures']} failed"
        assert r["median_ms"], f"{r['profile']} {r['change']}: no measurement"
    return runs


def test_the_recorded_exam_is_within_15_percent() -> None:
    lab = json.loads(LAB.read_text(encoding="utf-8"))
    exam = _exam(lab)
    profiles = {r["profile"] for r in exam}
    changes = {r["change"] for r in exam}
    assert len(profiles) >= 8, "the exam needs at least 8 link profiles"
    assert len(changes) >= 4, "the exam needs at least 4 changes"
    assert len(exam) == len(profiles) * len(changes), "every profile with every change"
    for run in exam:
        error = abs(_modelled(run) - run["median_ms"]) / run["median_ms"]
        assert error <= LIMIT, f"{run['profile']} {run['change']}: {error:.1%}"


def test_calibration_and_exam_never_share_a_link() -> None:
    lab = json.loads(LAB.read_text(encoding="utf-8"))
    cal = {json.dumps(r["link"], sort_keys=True) for r in lab["runs"] if r["set"] == "calibration"}
    exam = {json.dumps(r["link"], sort_keys=True) for r in lab["runs"] if r["set"] == "exam"}
    assert cal
    assert exam
    assert not cal & exam


def _docker_works() -> bool:
    docker = shutil.which("docker")
    if docker is None:
        return False
    return subprocess.run([docker, "info"], capture_output=True, check=False).returncode == 0


live = pytest.mark.skipif(
    os.environ.get("TWINLOCK_LAB") != "1" or not _docker_works(),
    reason="the lab needs Docker and TWINLOCK_LAB=1 (the CI's simulator lab job)",
)


@pytest.mark.slow
@live
# ADSL and GEO: a short and a long link. Fibre is left out of the live check:
# the model is 10-14% optimistic on links under 50 ms, so with a few connections
# fibre lands on either side of 15% (decision 55); the recorded exam covers it.
@pytest.mark.parametrize("profile", ["adsl", "geo"])
def test_the_live_lab_agrees_with_the_model(profile: str, tmp_path: Path) -> None:
    out = tmp_path / "lab.json"
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "lab.py"), "--set", "exam", "--profiles", profile,
         "--reps", "11", "-o", str(out)],
        capture_output=True, text=True, check=False, timeout=900,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    runs = _exam(json.loads(out.read_text(encoding="utf-8")))
    assert len(runs) == 4, "one run per change of the exam"
    for run in runs:
        error = abs(_modelled(run) - run["median_ms"]) / run["median_ms"]
        assert error <= LIMIT, f"{run['profile']} {run['change']}: {error:.1%}"
