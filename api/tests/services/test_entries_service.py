import datetime as dt
import threading
from types import SimpleNamespace

import pytest

from app.gamification import load_season_config
from app.schemas.entries import EntryCreate
from app.services.entries import (
    IdempotencyKeyReused,
    IdempotencyStore,
    InvalidCodes,
    default_month,
    month_bounds,
    validate_codes,
)

CFG = load_season_config(2027)


def body(**kw) -> EntryCreate:
    return EntryCreate(**({"consistency": "normale", "size": "media", "location": "lavoro"} | kw))


def test_month_bounds_handle_december_and_leap_february():
    assert month_bounds(2027, 12) == (dt.date(2027, 12, 1), dt.date(2028, 1, 1))
    assert month_bounds(2028, 2) == (dt.date(2028, 2, 1), dt.date(2028, 3, 1))


def test_default_month_follows_rome_not_utc():
    assert default_month(dt.datetime(2027, 3, 31, 22, 30, tzinfo=dt.UTC)) == 4
    assert default_month(dt.datetime(2027, 3, 31, 21, 30, tzinfo=dt.UTC)) == 3


def test_slug_rule_applies_when_the_config_has_no_tag_whitelist():
    validate_codes(CFG, body(tags=["a-b_c", "x1"]))
    with pytest.raises(InvalidCodes) as exc:
        validate_codes(CFG, body(tags=["Bad Tag"]))
    assert exc.value.fields == {"tags": "invalid_tag"}


def test_tag_whitelist_of_the_config_wins_when_present():
    cfg = SimpleNamespace(
        consistency=CFG.consistency,
        size=CFG.size,
        shape=CFG.shape,
        location=CFG.location,
        tags={"allowed": object()},
    )
    validate_codes(cfg, body(tags=["allowed"]))
    with pytest.raises(InvalidCodes) as exc:
        validate_codes(cfg, body(tags=["valid-but-unlisted"]))
    assert exc.value.fields == {"tags": "unknown_tag"}


class Ticker:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


def test_store_replays_within_ttl_and_runs_again_after():
    ticker, calls = Ticker(), []
    store = IdempotencyStore(ttl_s=600, clock=ticker)

    def produce():
        calls.append(1)
        return len(calls)

    assert store.run(1, "k", "fp", produce) == 1
    ticker.t = 599
    assert store.run(1, "k", "fp", produce) == 1
    ticker.t = 601
    assert store.run(1, "k", "fp", produce) == 2


def test_store_scopes_by_user_and_rejects_changed_payload():
    store = IdempotencyStore()
    assert store.run(1, "k", "a", lambda: "one") == "one"
    assert store.run(2, "k", "a", lambda: "two") == "two"
    with pytest.raises(IdempotencyKeyReused):
        store.run(1, "k", "b", lambda: "three")


def test_store_does_not_cache_failures_and_does_not_leak_slots():
    store = IdempotencyStore()

    def boom():
        raise RuntimeError

    for _ in range(3):
        with pytest.raises(RuntimeError):
            store.run(1, "k", "a", boom)
    assert store._slots == {}
    assert store.run(1, "k", "a", lambda: "ok") == "ok"


def test_store_serialises_concurrent_requests_with_the_same_key():
    store = IdempotencyStore()
    started, release, calls = threading.Event(), threading.Event(), []

    def slow():
        calls.append(1)
        started.set()
        release.wait(5)
        return "result"

    results: list[str] = []
    first = threading.Thread(target=lambda: results.append(store.run(1, "k", "a", slow)))
    first.start()
    assert started.wait(5)
    second = threading.Thread(target=lambda: results.append(store.run(1, "k", "a", slow)))
    second.start()
    release.set()
    first.join(5)
    second.join(5)

    assert results == ["result", "result"]
    assert len(calls) == 1


def test_store_is_bounded():
    store = IdempotencyStore(max_keys=5)
    for i in range(20):
        store.run(1, str(i), "a", lambda: None)
    assert len(store._slots) <= 6
