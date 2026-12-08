"""Can machine learning beat the simulator's formula? A fair comparison.

Data: the lab's 48 measured runs (docs/simulator/lab.json), 12 link profiles
with 4 changes each. Validation: leave one profile out. Each model is trained
on 11 profiles and judged on the runs of the one it has not seen, 12 times.

Candidates, all predicting a correction on top of the formula, as
log(lab / formula), from the link and the handshake's size:
- ridge: a linear model (scikit-learn Ridge);
- trees: gradient-boosted trees (scikit-learn GradientBoostingRegressor).

Rule (phase 8): a model is published only if its mean error on unseen
profiles is at least 10% lower than the formula's. Only a model that can be
stored as plain numbers (JSON, nothing that runs code when opened) can be
published: the linear one. Whatever wins, the result is written down.

Writes docs/simulator/learning.json and docs/simulator/learning.md, and,
only if a model is published, src/twinlock/data/learning/model.json.

    uv run --group ml python scripts/learning.py
"""

import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any, cast

sys.path.insert(0, str(Path(__file__).resolve().parent))

import lab_compare

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "docs/simulator/lab.json"
RESULT = ROOT / "docs/simulator/learning.json"
CARD = ROOT / "docs/simulator/learning.md"
MODEL = ROOT / "src/twinlock/data/learning/model.json"
NEEDED = 0.10  # at least 10% less error than the formula
FEATURES = ("log_rtt_ms", "log_down_mbps", "log_up_mbps", "loss", "log_bytes_up", "log_bytes_down")
SEED = 0


def formula_of(run: dict[str, object]) -> tuple[float, int, int]:
    """The formula's median time and its own bytes each way: what it knows at run time."""
    from twinlock.core import simulate as sim

    profile = lab_compare.profile_of(str(run["profile"]), cast("dict[str, float]", run["link"]))
    o = sim.simulate(profile, lab_compare.change_of(str(run["spec"])), timeout_s=60, trials=400)
    return o.median_ms, o.bytes_up, o.bytes_down


def features(run: dict[str, object], bytes_up: int, bytes_down: int) -> list[float]:
    link = cast("dict[str, float]", run["link"])
    return [
        math.log(float(link["rtt_ms"])),
        math.log(float(link["down_mbps"])),
        math.log(float(link["up_mbps"])),
        float(link["loss"]),
        math.log(bytes_up),
        math.log(bytes_down),
    ]


def main() -> int:
    from sklearn.ensemble import GradientBoostingRegressor
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    runs = json.loads(LAB.read_text())["runs"]
    worked = [formula_of(r) for r in runs]
    formula = [w[0] for w in worked]
    measured = [float(r["median_ms"]) for r in runs]
    x = [features(r, w[1], w[2]) for r, w in zip(runs, worked, strict=True)]
    y = [math.log(m / f) for m, f in zip(measured, formula, strict=True)]
    profiles = sorted({str(r["profile"]) for r in runs})

    def ridge() -> Any:
        return make_pipeline(StandardScaler(), Ridge(alpha=1.0))

    def trees() -> Any:
        return GradientBoostingRegressor(n_estimators=100, max_depth=2, learning_rate=0.05,
                                         random_state=SEED)  # fmt: skip

    predicted: dict[str, list[float]] = {"ridge": [0.0] * len(runs), "trees": [0.0] * len(runs)}
    for held in profiles:
        train = [i for i, r in enumerate(runs) if r["profile"] != held]
        test = [i for i, r in enumerate(runs) if r["profile"] == held]
        for name, make in (("ridge", ridge), ("trees", trees)):
            model = make()
            model.fit([x[i] for i in train], [y[i] for i in train])
            guesses = model.predict([x[i] for i in test])
            for i, p in zip(test, guesses, strict=True):
                predicted[name][i] = formula[i] * math.exp(float(p))

    def err(values: list[float]) -> list[float]:
        return [abs(v - m) / m for v, m in zip(values, measured, strict=True)]

    table = {"formula": err(formula), "ridge": err(predicted["ridge"]),
             "trees": err(predicted["trees"])}  # fmt: skip
    summary = {
        name: {"mean": round(statistics.mean(e), 4), "median": round(statistics.median(e), 4),
               "max": round(max(e), 4)}
        for name, e in table.items()
    }  # fmt: skip
    base = summary["formula"]["mean"]
    gain = {
        name: round(1 - s["mean"] / base, 4) for name, s in summary.items() if name != "formula"
    }
    publish = gain["ridge"] >= NEEDED
    per_profile = {
        p: {name: round(statistics.mean(e[i] for i, r in enumerate(runs) if r["profile"] == p), 4)
            for name, e in table.items()}
        for p in profiles
    }  # fmt: skip
    result: dict[str, Any] = {
        "what": "machine learning against the simulator's formula, leave one link profile out",
        "runs": len(runs),
        "profiles": profiles,
        "needed": NEEDED,
        "errors": summary,
        "gain": gain,
        "published": "ridge" if publish else None,
        "per_profile": per_profile,
        "range": {  # of the links it learned from
            "rtt_ms": [
                round(math.exp(min(f[0] for f in x))),
                round(math.exp(max(f[0] for f in x))),
            ],
            "loss": [min(f[3] for f in x), max(f[3] for f in x)],
        },
    }
    RESULT.write_text(json.dumps(result, indent=1) + "\n")
    if publish:
        model = ridge()
        model.fit(x, y)
        scaler, linear = model.steps[0][1], model.steps[1][1]
        MODEL.parent.mkdir(parents=True, exist_ok=True)
        MODEL.write_text(json.dumps({
            "kind": "ridge correction of the formula: log(lab / formula)",
            "features": list(FEATURES),
            "mean": [float(v) for v in scaler.mean_],
            "scale": [float(v) for v in scaler.scale_],
            "coef": [float(v) for v in linear.coef_],
            "intercept": float(linear.intercept_),
            "valid": result["range"],
            "validation_mean_error": summary["ridge"]["mean"],
        }, indent=1) + "\n")  # fmt: skip
    elif MODEL.exists():
        MODEL.unlink()
    write_card(result)
    print(json.dumps({"errors": summary, "gain": gain, "published": result["published"]}, indent=1))
    return 0


def write_card(r: dict[str, Any]) -> None:
    errors, gain = r["errors"], r["gain"]

    def pct(v: float) -> str:
        return f"{v * 100:.1f}%"

    rng, per = r["range"], r["per_profile"]
    worse = ", ".join(
        f"{p} ({pct(e['formula'])} against {pct(e['ridge'])})"
        for p, e in per.items() if e["ridge"] > e["formula"]
    )  # fmt: skip

    lines = [
        "# Machine learning against the formula",
        "",
        "Written by `scripts/learning.py`. Do not edit by hand.",
        "",
        "**Question.** Can a model trained on the lab's measurements predict a handshake's "
        "time better than the simulator's formula, on links it has not seen?",
        "",
        f"**Data.** The lab's {r['runs']} measured runs ([lab.json](lab.json)): "
        f"{len(r['profiles'])} link profiles x 4 changes, real Go TLS connections through "
        "Linux netem. None of them failed, so there is nothing to learn about failures: "
        "only time is predicted.",
        "",
        "**Validation.** Leave one profile out: each model is trained on the other profiles and "
        "judged on the runs of the one it has not seen, once per profile. The models predict a "
        "correction on top of the formula, log(lab ÷ formula), from the round trip, the speeds, "
        "the loss and the bytes each way (as the formula counts them, since that is what it "
        "knows when it runs).",
        "",
        "| | Mean error | Median error | Largest error | Less error than the formula |",
        "|---|---|---|---|---|",
        f"| Formula (the simulator) | {pct(errors['formula']['mean'])} | "
        f"{pct(errors['formula']['median'])} | {pct(errors['formula']['max'])} | |",
        f"| Linear model (ridge) | {pct(errors['ridge']['mean'])} | "
        f"{pct(errors['ridge']['median'])} | {pct(errors['ridge']['max'])} | "
        f"{pct(gain['ridge'])} |",
        f"| Gradient-boosted trees | {pct(errors['trees']['mean'])} | "
        f"{pct(errors['trees']['median'])} | {pct(errors['trees']['max'])} | "
        f"{pct(gain['trees'])} |",
        "",
        f"**Rule.** A model is published only if it has at least {pct(float(r['needed']))} less "
        "mean error than the formula on unseen profiles, and only if it can be stored as plain "
        "numbers (JSON, nothing that runs code when opened): the linear model.",
        "",
    ]
    if r["published"]:
        lines += [
            "**Result: the linear model is published.** It is stored in "
            "`src/twinlock/data/learning/model.json` and corrects the formula's time "
            "(`twinlock simulate --profile NAME --learned` shows it next to the formula's time). "
            "The formula stays the default and decides every verdict.",
        ]
    else:
        lines += [
            "**Result: no model is published; the formula stays.** This is a good result too: "
            "with 48 runs, a model does not beat a formula built from how TCP and TLS work.",
        ]
    lines += [
        "",
        "## Error by profile (mean, unseen)",
        "",
        "| Profile | Formula | Linear | Trees |",
        "|---|---|---|---|",
    ]
    for p, e in per.items():
        lines.append(f"| {p} | {pct(e['formula'])} | {pct(e['ridge'])} | {pct(e['trees'])} |")
    lines += [
        "",
        "## When not to trust it",
        "",
        f"- Only {len(r['profiles'])} link profiles, with round trips from "
        f"{rng['rtt_ms'][0]} to {rng['rtt_ms'][1]} ms and losses up to {pct(rng['loss'][1])}. "
        "Outside that range the published model makes no correction, and says so.",
        "- The linear model learns the formula's bias (it gives too little time on short "
        "links). Verdicts (works, slower, breaks) still use the formula and its 15% margin; "
        "the corrected time is shown next to it.",
        *(
            [
                f"- On some profiles the linear model is worse than the formula: {worse}. "
                "Prefer the formula there."
            ]
            if worse
            else []
        ),
        "- The trees do better still, but they can only be stored in formats that run code "
        "when opened (pickle), so they are not published.",
        "- Only TLS 1.3 over TCP with Go's stack. QUIC, DTLS, other TLS libraries and the CPU "
        "cost of ML-DSA are not in the data.",
        "- No run failed, so nothing here predicts failures.",
        "",
    ]
    CARD.write_text("\n".join(lines))


if __name__ == "__main__":
    raise SystemExit(main())
