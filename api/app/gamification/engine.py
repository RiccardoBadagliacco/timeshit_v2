from __future__ import annotations

import datetime as dt
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo

from app.gamification.config import (
    HOME_LOCATION,
    UNSUPPORTED_CONDITION_TYPES,
    AchievementDef,
    LevelCurve,
    SeasonConfig,
)

DIMENSIONS = ("consistency", "size", "shape", "location")


@dataclass(frozen=True, slots=True)
class EntryFact:
    occurred_at: dt.datetime
    local_date: dt.date
    consistency: str | None
    size: str | None
    shape: str | None
    location: str | None
    lat: float | None
    lng: float | None
    xp_awarded: int
    weight_g: int
    id: int | None = None
    country_code: str | None = None

    def __post_init__(self) -> None:
        if self.occurred_at.tzinfo is None or self.occurred_at.utcoffset() is None:
            raise ValueError("occurred_at must be timezone-aware")


@dataclass(frozen=True, slots=True)
class Unlock:
    code: str
    unlocked_at: dt.datetime


@dataclass(slots=True)
class SeasonStats:
    total: int = 0
    xp: int = 0
    weight_g: int = 0
    streak_cur: int = 0
    streak_max: int = 0
    level: int = 1
    xp_in_level: int = 0
    xp_for_next: int = 100
    consistency_counts: dict[str, int] = field(default_factory=dict)
    size_counts: dict[str, int] = field(default_factory=dict)
    shape_counts: dict[str, int] = field(default_factory=dict)
    location_counts: dict[str, int] = field(default_factory=dict)
    last_at: dt.datetime | None = None

    def to_counts(self) -> dict[str, dict[str, int]]:
        return {
            "consistency": dict(self.consistency_counts),
            "size": dict(self.size_counts),
            "shape": dict(self.shape_counts),
            "location": dict(self.location_counts),
        }


def local_date_of(moment: dt.datetime, tz: str | ZoneInfo) -> dt.date:
    if moment.tzinfo is None:
        raise ValueError("datetime must be timezone-aware")
    zone = ZoneInfo(tz) if isinstance(tz, str) else tz
    return moment.astimezone(zone).date()


def compute_xp(
    cfg: SeasonConfig,
    consistency: str | None,
    size: str | None,
    location: str | None,
    shape: str | None = None,
) -> int:
    def xp(table: dict, code: str | None) -> int:
        cat = table.get(code or "")
        return cat.xp if cat else 0

    return (
        cfg.base_xp
        + xp(cfg.consistency, consistency)
        + xp(cfg.size, size)
        + xp(cfg.location, location)
        + xp(cfg.shape, shape)
    )


def level_from_xp(total_xp: int, curve: LevelCurve | None = None) -> tuple[int, int, int]:
    per_level = (curve or LevelCurve()).xp_per_level
    total_xp = max(total_xp, 0)
    return total_xp // per_level + 1, total_xp % per_level, per_level


def rank_title(level: int, curve: LevelCurve) -> str:
    if not curve.ranks:
        raise ValueError("level curve has no ranks")
    title = curve.ranks[0].title
    for rank in curve.ranks:
        if level >= rank.min_level:
            title = rank.title
    return title


def weight_of(cfg: SeasonConfig, size: str | None) -> int:
    cat = cfg.size.get(size or "")
    return cat.weight_g if cat else cfg.default_weight_g


def make_entry(
    cfg: SeasonConfig,
    occurred_at: dt.datetime,
    consistency: str | None = None,
    size: str | None = None,
    location: str | None = None,
    shape: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    xp_awarded: int | None = None,
    id: int | None = None,
    country_code: str | None = None,
) -> EntryFact:
    return EntryFact(
        occurred_at=occurred_at,
        local_date=local_date_of(occurred_at, cfg.tz),
        consistency=consistency,
        size=size,
        shape=shape,
        location=location,
        lat=lat,
        lng=lng,
        xp_awarded=(
            compute_xp(cfg, consistency, size, location, shape)
            if xp_awarded is None
            else xp_awarded
        ),
        weight_g=weight_of(cfg, size),
        id=id,
        country_code=country_code,
    )


def _chronological(entries: Iterable[EntryFact]) -> list[EntryFact]:
    return sorted(entries, key=lambda e: (e.occurred_at, e.id or 0))


class _Replay:
    """Incremental season state, advanced one entry at a time in chronological order."""

    def __init__(self, cfg: SeasonConfig) -> None:
        self.tz = cfg.tz
        self.total = 0
        self.counts: dict[str, Counter[str]] = {d: Counter() for d in DIMENSIONS}
        self.prev: EntryFact | None = None
        self.run = 0
        self.run_max = 0
        self.day_count = 0
        self.day_max = 0
        self.day_cons: set[str] = set()
        self.day_cons_max = 0
        self.weekend = 0
        self.precisions = {
            a.condition.precision
            for a in cfg.achievements
            if a.condition.type == "unique_locations"
        }
        self.places: dict[int, set[tuple[float, float]]] = {p: set() for p in self.precisions}
        self.countries: set[str] = set()
        self.gap = 0
        self.gap_max = 0
        self.delta: dt.timedelta | None = None

    def advance(self, e: EntryFact) -> None:
        prev = self.prev
        self.total += 1
        for dim in DIMENSIONS:
            code = getattr(e, dim)
            if code:
                self.counts[dim][code] += 1

        same_day = prev is not None and prev.local_date == e.local_date
        if prev is None:
            self.run, self.gap = 1, 0
        elif same_day:
            self.gap = 0
        else:
            days = (e.local_date - prev.local_date).days
            self.run = self.run + 1 if days == 1 else 1
            self.gap = max(days - 1, 0)
        self.run_max = max(self.run_max, self.run)
        self.gap_max = max(self.gap_max, self.gap)

        if not same_day:
            self.day_count = 0
            self.day_cons = set()
        self.day_count += 1
        self.day_max = max(self.day_max, self.day_count)
        if e.consistency:
            self.day_cons.add(e.consistency)
        self.day_cons_max = max(self.day_cons_max, len(self.day_cons))

        if e.local_date.weekday() >= 5:
            self.weekend += 1

        if e.lat is not None and e.lng is not None and e.location != HOME_LOCATION:
            for p, places in self.places.items():
                places.add((round(e.lat, p), round(e.lng, p)))
        if e.country_code:
            self.countries.add(e.country_code)

        self.delta = e.occurred_at - prev.occurred_at if prev is not None else None
        self.prev = e

    def satisfied(self, ach: AchievementDef, e: EntryFact) -> bool:
        c = ach.condition
        match c.type:
            case "total_poops":
                return self.total >= c.count
            case "consistency_count":
                return self.counts["consistency"][c.code] >= c.count
            case "size_count":
                return self.counts["size"][c.code] >= c.count
            case "location_count":
                return self.counts["location"][c.code] >= c.count
            case "shape_count":
                return self.counts["shape"][c.code] >= c.count
            case "time_range":
                t = e.occurred_at.astimezone(self.tz).time().replace(tzinfo=None)
                if c.start <= c.end:
                    return c.start <= t <= c.end
                return t >= c.start or t <= c.end
            case "date":
                return e.local_date == c.date
            case "daily_streak":
                return self.run >= c.days
            case "unique_locations":
                return len(self.places[c.precision]) >= c.count
            case "poops_in_one_day":
                return self.day_count >= c.count
            case "weekend_poops":
                return self.weekend >= c.count
            case "days_without_poop":
                return self.gap >= c.days
            case "max_minutes_between_two_poops":
                return self.delta is not None and self.delta <= dt.timedelta(minutes=c.minutes)
            case "unique_consistency_in_day":
                return len(self.day_cons) >= c.count
            case "countries":
                return len(self.countries) >= c.count
            case _:
                return False

    def measure(self, ach: AchievementDef) -> tuple[int, int]:
        c = ach.condition
        match c.type:
            case "total_poops":
                return self.total, c.count
            case "consistency_count" | "size_count" | "location_count" | "shape_count":
                dim = c.type.removesuffix("_count")
                return self.counts[dim][c.code], c.count
            case "daily_streak":
                return self.run_max, c.days
            case "unique_locations":
                return len(self.places[c.precision]), c.count
            case "poops_in_one_day":
                return self.day_max, c.count
            case "weekend_poops":
                return self.weekend, c.count
            case "days_without_poop":
                return self.gap_max, c.days
            case "unique_consistency_in_day":
                return self.day_cons_max, c.count
            case "countries":
                return (len(self.countries) if ach.supported else 0), c.count
            case "distance_from_home_km":
                return 0, int(c.km)
            case _:
                return 0, 1


def compute_stats(
    cfg: SeasonConfig, entries: Sequence[EntryFact], today: dt.date | None = None
) -> SeasonStats:
    ordered = _chronological(entries)
    replay = _Replay(cfg)
    for e in ordered:
        replay.advance(e)

    xp = sum(e.xp_awarded for e in ordered)
    level, xp_in_level, xp_for_next = level_from_xp(xp, cfg.level_curve)
    ref = today or dt.datetime.now(cfg.tz).date()
    streak_cur = 0
    if replay.prev is not None and (ref - replay.prev.local_date).days <= 1:
        streak_cur = replay.run

    return SeasonStats(
        total=replay.total,
        xp=xp,
        weight_g=sum(e.weight_g for e in ordered),
        streak_cur=streak_cur,
        streak_max=replay.run_max,
        level=level,
        xp_in_level=xp_in_level,
        xp_for_next=xp_for_next,
        consistency_counts=dict(replay.counts["consistency"]),
        size_counts=dict(replay.counts["size"]),
        shape_counts=dict(replay.counts["shape"]),
        location_counts=dict(replay.counts["location"]),
        last_at=replay.prev.occurred_at if replay.prev else None,
    )


def _supported(cfg: SeasonConfig) -> list[AchievementDef]:
    return [
        a
        for a in sorted(cfg.achievements, key=lambda a: a.sort)
        if a.supported and a.condition.type not in UNSUPPORTED_CONDITION_TYPES
    ]


def evaluate_achievements(
    cfg: SeasonConfig, entries: Sequence[EntryFact], already_unlocked: Iterable[str] = ()
) -> list[Unlock]:
    """Chronological replay; each unlock is stamped with the entry that first satisfied it."""
    done = set(already_unlocked)
    pending = [a for a in _supported(cfg) if a.code not in done]
    replay = _Replay(cfg)
    unlocks: list[Unlock] = []
    for e in _chronological(entries):
        if not pending:
            break
        replay.advance(e)
        still = []
        for a in pending:
            if replay.satisfied(a, e):
                unlocks.append(Unlock(a.code, e.occurred_at))
            else:
                still.append(a)
        pending = still
    return unlocks


def progress(cfg: SeasonConfig, entries: Sequence[EntryFact]) -> dict[str, tuple[int, int]]:
    replay = _Replay(cfg)
    reached: set[str] = set()
    supported = _supported(cfg)
    for e in _chronological(entries):
        replay.advance(e)
        for a in supported:
            if a.code not in reached and replay.satisfied(a, e):
                reached.add(a.code)

    result: dict[str, tuple[int, int]] = {}
    for a in sorted(cfg.achievements, key=lambda a: a.sort):
        current, target = replay.measure(a)
        result[a.code] = (target, target) if a.code in reached else (min(current, target), target)
    return result
