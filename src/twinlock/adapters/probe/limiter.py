"""At most one connection per second to each address and port."""

import threading
import time
from collections.abc import Callable

MIN_INTERVAL = 1.0  # seconds; a brake, not a tuning knob


class RateLimiter:
    def __init__(
        self,
        interval: float = MIN_INTERVAL,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if interval < MIN_INTERVAL:
            raise ValueError(f"the interval cannot be shorter than {MIN_INTERVAL} s")
        self.interval, self.clock, self.sleep = interval, clock, sleep
        self.last: dict[tuple[str, int], float] = {}
        self.lock = threading.Lock()

    def wait(self, key: tuple[str, int]) -> None:
        """Block until the next connection to `key` is allowed, then book it."""
        with self.lock:
            now = self.clock()
            previous = self.last.get(key)
            start = now if previous is None else max(now, previous + self.interval)
            self.last[key] = start
        if start > now:
            self.sleep(start - now)
