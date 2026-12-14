import math
import threading
import time
from collections.abc import Callable, Hashable


class TokenBucketLimiter:
    def __init__(
        self,
        capacity: int = 30,
        per_seconds: float = 60.0,
        *,
        max_keys: int = 10_000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._capacity = float(capacity)
        self._rate = capacity / per_seconds
        self._max_keys = max_keys
        self._clock = clock
        self._buckets: dict[Hashable, tuple[float, float]] = {}
        self._lock = threading.Lock()

    def acquire(self, key: Hashable) -> float:
        """Consume one token; return 0 if allowed, else seconds until the next token."""
        now = self._clock()
        with self._lock:
            tokens, last = self._buckets.get(key, (self._capacity, now))
            tokens = min(self._capacity, tokens + (now - last) * self._rate)
            if tokens < 1.0:
                self._buckets[key] = (tokens, now)
                return (1.0 - tokens) / self._rate
            self._buckets[key] = (tokens - 1.0, now)
            if len(self._buckets) > self._max_keys:
                self._evict(now)
            return 0.0

    def _evict(self, now: float) -> None:
        refill_s = self._capacity / self._rate
        for key in [k for k, (_, last) in self._buckets.items() if now - last >= refill_s]:
            del self._buckets[key]
        while len(self._buckets) > self._max_keys:
            del self._buckets[next(iter(self._buckets))]


def retry_after_header(wait_s: float) -> str:
    return str(max(1, math.ceil(wait_s)))
