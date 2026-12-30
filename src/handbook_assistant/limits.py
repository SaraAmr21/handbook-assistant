"""Stop one visitor from using up the free quota."""

import time
from collections.abc import Callable
from threading import Lock


class RateLimiter:
    """Allow each visitor only so many requests in each time window."""

    def __init__(
        self,
        limits: tuple[tuple[int, int], ...],  # (window in seconds, max requests)
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.limits = limits
        self.clock = clock
        self.seen: dict[str, list[float]] = {}  # visitor -> times of requests
        self.lock = Lock()  # FastAPI handles several requests at once

    def allow(self, visitor: str) -> bool:
        now = self.clock()
        longest = max(window for window, _ in self.limits)
        with self.lock:
            times = [t for t in self.seen.get(visitor, []) if now - t < longest]
            allowed = all(
                sum(now - t < window for t in times) < maximum
                for window, maximum in self.limits
            )
            if allowed:
                times.append(now)
            self.seen[visitor] = times
            return allowed
