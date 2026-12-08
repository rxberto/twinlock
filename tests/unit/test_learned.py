"""The learned correction: published only if it beat the formula by 10%, stored as JSON."""

import json
import math
import statistics
import sys
from pathlib import Path

import pytest

from twinlock.adapters.learned_model import published
from twinlock.core import simulate as sim
from twinlock.core.learned import Correction, LearnedError
from twinlock.core.links import default_links

ROOT = Path(__file__).resolve().parents[2]
RESULT = json.loads((ROOT / "docs/simulator/learning.json").read_text())
MODEL = ROOT / "src/twinlock/data/learning/model.json"


def test_published_only_if_it_beats_the_formula_by_ten_percent() -> None:
    assert RESULT["needed"] == 0.10
    beat = RESULT["gain"]["ridge"] >= RESULT["needed"]
    assert (RESULT["published"] == "ridge") == beat
    assert MODEL.exists() == beat
    gain = 1 - RESULT["errors"]["ridge"]["mean"] / RESULT["errors"]["formula"]["mean"]
    assert gain == pytest.approx(RESULT["gain"]["ridge"], abs=1e-3)


def test_the_model_file_is_plain_numbers() -> None:
    if not MODEL.exists():
        pytest.skip("no model published")
    text = MODEL.read_bytes()
    assert not text.startswith(b"\x80")  # not a pickle
    data = json.loads(text)
    assert set(data) >= {"mean", "scale", "coef", "intercept", "valid"}


def test_the_shipped_model_corrects_the_lab_runs() -> None:
    model = published()
    if model is None:
        pytest.skip("no model published")
    sys.path.insert(0, str(ROOT / "scripts"))
    import lab_compare

    runs = json.loads((ROOT / "docs/simulator/lab.json").read_text())["runs"]
    before, after = [], []
    for r in runs:
        profile = lab_compare.profile_of(r["profile"], r["link"])
        o = sim.simulate(profile, lab_compare.change_of(r["spec"]), timeout_s=60, trials=400)
        factor = model.factor(profile, o.bytes_up, o.bytes_down)
        assert factor is not None
        before.append(abs(o.median_ms - r["median_ms"]) / r["median_ms"])
        after.append(abs(o.median_ms * factor - r["median_ms"]) / r["median_ms"])
    assert statistics.mean(after) < statistics.mean(before)


def test_no_correction_outside_what_it_learned() -> None:
    model = published()
    if model is None:
        pytest.skip("no model published")
    lan = default_links().profiles["lan"]  # a round trip far below the lab's
    assert lan.rtt_ms.value < model.rtt_ms[0]
    assert model.factor(lan, 500, 5000) is None
    lossy = default_links().profiles["fibre"].with_values(loss=0.2)
    assert model.factor(lossy, 500, 5000) is None
    fibre = default_links().profiles["fibre"]
    factor = model.factor(fibre, 1600, 12000)
    assert factor is not None
    assert math.isfinite(factor)


@pytest.mark.parametrize("bad", [[], {"mean": [1]}, {"mean": "x", "scale": [], "coef": []}])
def test_a_bad_model_file_is_refused(bad: object) -> None:
    with pytest.raises(LearnedError):
        Correction.from_json(bad)


def _shipped() -> dict[str, object]:
    path = Path(__file__).parents[2] / "src/twinlock/data/learning/model.json"
    data: dict[str, object] = json.loads(path.read_text())
    return data


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_a_model_with_a_number_that_is_not_finite_is_refused(value: float) -> None:
    data = _shipped()
    data["intercept"] = value
    with pytest.raises(LearnedError):
        Correction.from_json(data)


def test_a_correction_no_real_fit_could_give_is_not_known() -> None:
    """Found by the fuzzer: a huge weight made exp() overflow instead of answering."""
    data = _shipped()
    data["intercept"] = 1e6
    fibre = default_links().profiles["fibre"]
    assert Correction.from_json(data).factor(fibre, 1600, 12000) is None
    data["intercept"] = -1e6  # nearly zero would mean a free handshake
    assert Correction.from_json(data).factor(fibre, 1600, 12000) is None
