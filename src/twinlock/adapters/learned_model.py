"""The published learned correction, read from the package as plain JSON (never pickle)."""

import json
from importlib import resources

from twinlock.core.learned import Correction, LearnedError


def published() -> Correction | None:
    """The model scripts/learning.py published, or None if none beat the formula."""
    path = resources.files("twinlock.data") / "learning" / "model.json"
    if not path.is_file():
        return None
    try:
        return Correction.from_json(json.loads(path.read_text(encoding="utf-8")))
    except json.JSONDecodeError as err:
        raise LearnedError(f"the model file is not JSON: {err}") from None
