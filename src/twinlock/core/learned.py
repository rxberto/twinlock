"""The published learned correction of the simulator's time (see docs/simulator/learning.md).

A linear model, stored as plain numbers, that predicts log(lab / formula)
from the link and the handshake's size. Applying it is arithmetic: nothing is
unpickled or run. Outside the range of links it was trained on, it gives no
correction (None): it says it does not know rather than guess.
"""

import math
from dataclasses import dataclass

from twinlock.core.links import Profile


class LearnedError(ValueError):
    pass


# The lab and the formula agree within tens of percent; a correction beyond ten
# times either way cannot come from a real fit, so it is "not known".
MAX_LOG_FACTOR = math.log(10)


@dataclass(frozen=True, slots=True)
class Correction:
    mean: tuple[float, ...]
    scale: tuple[float, ...]
    coef: tuple[float, ...]
    intercept: float
    rtt_ms: tuple[float, float]
    loss: tuple[float, float]
    validation_mean_error: float

    @classmethod
    def from_json(cls, data: object) -> "Correction":
        if not isinstance(data, dict):
            raise LearnedError("the model must be a JSON object")
        try:
            vectors = [tuple(float(v) for v in data[k]) for k in ("mean", "scale", "coef")]
            valid = data["valid"]
            c = cls(
                vectors[0], vectors[1], vectors[2], float(data["intercept"]),
                (float(valid["rtt_ms"][0]), float(valid["rtt_ms"][1])),
                (float(valid["loss"][0]), float(valid["loss"][1])),
                float(data["validation_mean_error"]),
            )  # fmt: skip
        except (KeyError, TypeError, ValueError, IndexError) as err:
            raise LearnedError(f"the model file is not as expected: {err}") from None
        if not len(c.mean) == len(c.scale) == len(c.coef) == 6 or 0 in c.scale:
            raise LearnedError("the model must have six features")
        numbers = (*c.mean, *c.scale, *c.coef, c.intercept, *c.rtt_ms, *c.loss)
        if not all(math.isfinite(n) for n in (*numbers, c.validation_mean_error)):
            raise LearnedError("every number of the model must be finite")
        return c

    def factor(self, profile: Profile, bytes_up: int, bytes_down: int) -> float | None:
        """lab ÷ formula for this link, or None outside the links it was trained on
        or when the answer is beyond anything a real fit gives."""
        rtt, loss = profile.rtt_ms.value, profile.loss.value
        if not (self.rtt_ms[0] <= rtt <= self.rtt_ms[1] and self.loss[0] <= loss <= self.loss[1]):
            return None
        if min(rtt, profile.down_mbps.value, profile.up_mbps.value, bytes_up, bytes_down) <= 0:
            return None
        x = (
            math.log(rtt), math.log(profile.down_mbps.value), math.log(profile.up_mbps.value),
            loss, math.log(bytes_up), math.log(bytes_down),
        )  # fmt: skip
        z = self.intercept + sum(
            c * (v - m) / s for c, v, m, s in zip(self.coef, x, self.mean, self.scale, strict=True)
        )
        if not abs(z) <= MAX_LOG_FACTOR:  # also catches nan
            return None
        return math.exp(z)
