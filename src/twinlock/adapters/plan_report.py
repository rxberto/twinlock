"""The migration plan of a twin, for the command line, the API and the agent."""

from dataclasses import asdict
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from twinlock.core import plan
from twinlock.core import simulate as sim
from twinlock.core.links import Links
from twinlock.core.priority import Weights, score

if TYPE_CHECKING:
    from twinlock.adapters.store.twin_db import Twin

DEFAULT_BUDGET = 10  # tasks per wave (assumed; --budget changes it)


def build(
    twin: "Twin", at: datetime, forget: timedelta, weights: Weights, links: Links, budget: int
) -> dict[str, object]:
    snap = twin.snapshot(at, forget)
    kinds = twin.kinds()
    scores = {f.subject: score(f, weights).total for f in twin.facts(at, forget)}
    verdicts = sim.what_if(snap, kinds, links, sim.PRESETS["hybrid"])
    tasks = plan.tasks_from(snap, scores, verdicts)
    waves = plan.schedule(tasks, budget)
    counts = {a: sum(1 for t in tasks if t.action == a) for a in plan.ACTION_ORDER}
    return {
        "at": at.isoformat(),
        "change": "hybrid key exchange (X25519MLKEM768)",
        "budget": {
            "value": budget,
            "origin": "assumed",
            "source": "tasks per wave, set by the user",
        },
        "tasks": len(tasks),
        "counts": counts,
        "waves": [
            {"number": w.number, "tasks": [asdict(t) | {"after": list(t.after)} for t in w.tasks]}
            for w in waves
        ],
    }
