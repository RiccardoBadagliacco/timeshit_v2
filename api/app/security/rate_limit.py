import math
import threading
import time
from collections import OrderedDict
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
        # Least recently used first: acquire() moves the touched key to the end.
        self._buckets: OrderedDict[Hashable, tuple[float, float]] = OrderedDict()
        self._lock = threading.Lock()

    def acquire(self, key: Hashable) -> float:
        """Consume one token; return 0 if allowed, else seconds until the next token."""
        now = self._clock()
        with self._lock:
            tokens, last = self._buckets.get(key, (self._capacity, now))
            tokens = min(self._capacity, tokens + (now - last) * self._rate)
            wait_s = 0.0
            if tokens < 1.0:
                wait_s = (1.0 - tokens) / self._rate
            else:
                tokens -= 1.0
            self._buckets[key] = (tokens, now)
            self._buckets.move_to_end(key)
            if len(self._buckets) > self._max_keys:
                self._evict(now, keep=key)
            return wait_s

    def _tokens(self, bucket: tuple[float, float], now: float) -> float:
        tokens, last = bucket
        return min(self._capacity, tokens + (now - last) * self._rate)

    def _evict(self, now: float, keep: Hashable) -> None:
        # A bucket below one token is a client being throttled: dropping it would hand that client
        # a fresh bucket, so a flood of throwaway keys could lift any limit. Those are never
        # evicted (they refill, and then count as full, within capacity/rate seconds); the table
        # may exceed max_keys while that many keys are throttled at once.
        for key, bucket in list(self._buckets.items()):
            if key != keep and self._tokens(bucket, now) >= self._capacity:
                del self._buckets[key]
        # Down to a low-water mark so the O(n) scan runs once per ~10% of inserts, not on each one.
        target = self._max_keys - self._max_keys // 10
        for key, bucket in list(self._buckets.items()):
            if len(self._buckets) <= target:
                break
            if key != keep and self._tokens(bucket, now) >= 1.0:
                del self._buckets[key]


def retry_after_header(wait_s: float) -> str:
    return str(max(1, math.ceil(wait_s)))
