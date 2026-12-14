import pytest

from app.security.rate_limit import TokenBucketLimiter


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


def _limiter(clock: Clock, **kwargs: int) -> TokenBucketLimiter:
    return TokenBucketLimiter(capacity=2, per_seconds=3600, clock=clock, **kwargs)


def _exhaust(limiter: TokenBucketLimiter, key: str) -> None:
    assert limiter.acquire(key) == 0
    assert limiter.acquire(key) == 0
    assert limiter.acquire(key) > 0


def test_flooding_the_table_does_not_reset_a_limited_key(clock):
    limiter = _limiter(clock, max_keys=5)
    _exhaust(limiter, "victim")

    for i in range(200):
        clock.now += 0.01
        assert limiter.acquire(f"flood-{i}") == 0

    assert limiter.acquire("victim") > 0


def test_limited_key_survives_even_when_it_is_the_least_recently_used(clock):
    limiter = _limiter(clock, max_keys=3)
    _exhaust(limiter, "victim")
    for i in range(10):
        limiter.acquire(f"other-{i}")
    assert "victim" in limiter._buckets


def test_table_stays_bounded_by_dropping_unlimited_keys(clock):
    limiter = _limiter(clock, max_keys=5)
    for i in range(100):
        limiter.acquire(f"k-{i}")
    assert len(limiter._buckets) <= 5


def test_refilled_keys_go_first_then_least_recently_used(clock):
    limiter = _limiter(clock, max_keys=4)
    limiter.acquire("old-full")
    limiter.acquire("mid")
    limiter.acquire("mid")
    clock.now += 10
    limiter.acquire("recent")
    limiter.acquire("recent")
    clock.now += 3600
    limiter.acquire("recent")
    limiter.acquire("fresh-1")
    limiter.acquire("fresh-2")

    assert "recent" in limiter._buckets
    assert "old-full" not in limiter._buckets
    assert len(limiter._buckets) <= 4


def test_recently_used_key_is_kept_over_idle_ones(clock):
    limiter = TokenBucketLimiter(capacity=5, per_seconds=3600, clock=clock, max_keys=3)
    limiter.acquire("busy")
    limiter.acquire("idle-1")
    limiter.acquire("idle-2")
    limiter.acquire("busy")
    limiter.acquire("new")

    assert "busy" in limiter._buckets
    assert "idle-1" not in limiter._buckets


def test_limited_key_recovers_with_time_and_becomes_evictable(clock):
    limiter = _limiter(clock, max_keys=2)
    _exhaust(limiter, "victim")
    clock.now += 3600
    assert limiter.acquire("victim") == 0
    for i in range(10):
        limiter.acquire(f"k-{i}")
    assert len(limiter._buckets) <= 2


def test_all_limited_keys_are_kept_even_over_the_cap(clock):
    limiter = _limiter(clock, max_keys=2)
    for key in ("a", "b", "c"):
        _exhaust(limiter, key)
    assert all(limiter.acquire(key) > 0 for key in ("a", "b", "c"))
