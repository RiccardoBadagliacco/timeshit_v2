from __future__ import annotations

import datetime as dt
import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from sqlalchemy import Integer, and_, cast, func, select
from sqlalchemy.orm import Session

from app.gamification import SeasonConfig, load_season_config
from app.models import PoopEntry, Season, UserAchievement, UserSeasonStats
from app.schemas.bulletin import (
    BulletinCountOut,
    BulletinOut,
    BulletinStreakOut,
    BulletinTotalsOut,
    CityCountOut,
    CountryCountOut,
    NextTrophyOut,
    PeakWindowOut,
    PlacesOut,
    RegularityOut,
)
from app.services.metro import metros_of
from app.services.reminder_rules import ROME
from app.services.wrapped import LOCAL_TZ

HOURS_IN_DAY = 24
DAYS_IN_WEEK = 7
MINUTES_IN_DAY = 1440
PEAK_SLOT_HOURS = 2
TIMING_SPREAD_MIN = 180
CITIES_LIMIT = 10
COVERAGE_WEIGHT, TIMING_WEIGHT, NORMAL_WEIGHT = 0.5, 0.3, 0.2
NORMAL_CODE = "normale"
RATIO_DECIMALS = 4
AVERAGE_DECIMALS = 2
COUNTRIES_CONDITION = "countries"


@dataclass(frozen=True, slots=True)
class Period:
    first: dt.date
    last: dt.date

    @property
    def days(self) -> int:
        return (self.last - self.first).days + 1


@dataclass(frozen=True, slots=True)
class _Window:
    regularity: RegularityOut
    last_gap: dt.date | None


@dataclass(slots=True)
class _Mix:
    consistency: Counter[str | None] = field(default_factory=Counter)
    size: Counter[str | None] = field(default_factory=Counter)
    shape: Counter[str | None] = field(default_factory=Counter)
    entries: int = 0
    weight_g: int = 0
    xp: int = 0
    with_position: int = 0
    unresolved: int = 0


def _local_time():
    return func.timezone(LOCAL_TZ, PoopEntry.occurred_at)


def local_hour():
    return cast(func.extract("hour", _local_time()), Integer)


def minute_of_day():
    return local_hour() * 60 + cast(func.extract("minute", _local_time()), Integer)


def _mine(season_id: int, user_id: int):
    return (
        PoopEntry.season_id == season_id,
        PoopEntry.user_id == user_id,
        PoopEntry.deleted_at.is_(None),
    )


def _half_up(value: float) -> int:
    return math.floor(round(value, 9) + 0.5)


def _period(session: Session, season: Season, now: dt.datetime) -> Period:
    first = season.starts_at.astimezone(ROME).date()
    season_last = (season.ends_at - dt.timedelta(microseconds=1)).astimezone(ROME).date()
    if season.ends_at > now:
        last = min(now.astimezone(ROME).date(), season_last)
    else:
        # History ends where the group stopped, not at 31 December.
        latest = session.scalar(
            select(func.max(PoopEntry.local_date)).where(
                PoopEntry.season_id == season.id, PoopEntry.deleted_at.is_(None)
            )
        )
        last = min(latest or season_last, season_last)
    return Period(first, max(first, last))


def circular_spread_min(minutes: Sequence[int]) -> float:
    """Circular standard deviation of clock times, in minutes; infinite when they cancel out.

    Minutes are mapped to angles so 23:50 and 00:10 are 20 minutes apart, not 23 hours.
    """
    angles = [math.tau * m / MINUTES_IN_DAY for m in minutes]
    resultant = math.hypot(
        sum(math.cos(a) for a in angles) / len(angles),
        sum(math.sin(a) for a in angles) / len(angles),
    )
    if resultant <= 0:
        return math.inf
    return math.sqrt(-2 * math.log(min(1.0, resultant))) * MINUTES_IN_DAY / math.tau


def circular_timing(minutes: Sequence[int]) -> float:
    """1 minus the circular standard deviation of clock times over 180 min, floored at 0."""
    if len(minutes) < 2:
        return 1.0
    return max(0.0, 1 - circular_spread_min(minutes) / TIMING_SPREAD_MIN)


def _window(
    session: Session,
    cfg: SeasonConfig,
    season_id: int,
    user_id: int,
    period: Period,
    *,
    running: bool,
) -> _Window:
    week_from = max(period.first, period.last - dt.timedelta(days=period.last.weekday()))
    rows = session.execute(
        select(
            PoopEntry.local_date,
            PoopEntry.consistency,
            func.count(),
            func.min(minute_of_day()),
        )
        .where(
            *_mine(season_id, user_id),
            PoopEntry.local_date >= week_from,
            PoopEntry.local_date <= period.last,
        )
        .group_by(PoopEntry.local_date, PoopEntry.consistency)
    ).all()
    per_day: Counter[dt.date] = Counter()
    first_minute: dict[dt.date, int] = {}
    known = normal = 0
    for day, consistency, n, minute in rows:
        per_day[day] += n
        first_minute[day] = min(minute, first_minute.get(day, minute))
        if consistency in cfg.consistency:
            known += n
            normal += n if consistency == NORMAL_CODE else 0

    # While the season runs the last day is unfinished until it holds an entry: it neither counts
    # nor is a gap yet. An archived season has no day left to wait for.
    counted_to = (
        period.last if not running or period.last in per_day else period.last - dt.timedelta(days=1)
    )
    days_counted = max(0, (counted_to - week_from).days + 1)
    entries = sum(per_day.values())
    active_days = len(per_day)
    coverage = active_days / days_counted if days_counted else 0.0
    timing = circular_timing(list(first_minute.values())) if first_minute else 0.0
    share_normal = normal / known if known else None
    score = (
        _half_up(
            100
            * (
                COVERAGE_WEIGHT * coverage
                + TIMING_WEIGHT * timing
                + NORMAL_WEIGHT * (share_normal or 0.0)
            )
        )
        if days_counted
        else None
    )
    last_gap = next(
        (
            counted_to - dt.timedelta(days=i)
            for i in range(days_counted)
            if counted_to - dt.timedelta(days=i) not in per_day
        ),
        None,
    )
    return _Window(
        RegularityOut(
            score=score,
            week_from=week_from,
            week_to=period.last,
            entries=entries,
            active_days=active_days,
            days_counted=days_counted,
            coverage=round(coverage, RATIO_DECIMALS),
            timing=round(timing, RATIO_DECIMALS),
            normal=None if share_normal is None else round(share_normal, RATIO_DECIMALS),
        ),
        last_gap,
    )


def _calendar(
    session: Session, season_id: int, user_id: int
) -> tuple[list[int], list[int], Counter[dt.date]]:
    """One grouped scan: entries per hour of day, per weekday (Monday first) and per day."""
    hour = local_hour()
    rows = session.execute(
        select(PoopEntry.local_date, hour, func.count())
        .where(*_mine(season_id, user_id))
        .group_by(PoopEntry.local_date, hour)
    ).all()
    hours = [0] * HOURS_IN_DAY
    weekdays = [0] * DAYS_IN_WEEK
    per_day: Counter[dt.date] = Counter()
    for day, h, n in rows:
        hours[h] += n
        weekdays[day.weekday()] += n
        per_day[day] += n
    return hours, weekdays, per_day


def hours_of(session: Session, season_id: int, user_id: int) -> list[int]:
    hour = local_hour()
    counts = dict(
        session.execute(
            select(hour, func.count()).where(*_mine(season_id, user_id)).group_by(hour)
        ).all()
    )
    return [counts.get(h, 0) for h in range(HOURS_IN_DAY)]


def peak_hour_of(hours: Sequence[int]) -> int | None:
    """The busiest hour; on a tie the earliest wins, as in `rhythm_of`."""
    top = max(hours, default=0)
    return hours.index(top) if top else None


def peak_window_of(hours: Sequence[int]) -> PeakWindowOut | None:
    """The 2-hour slot [h, h+2) with most entries; the earliest wins a tie, no wrap at midnight."""
    total = sum(hours)
    if not total:
        return None
    sums = [hours[h] + hours[h + 1] for h in range(HOURS_IN_DAY - PEAK_SLOT_HOURS + 1)]
    start = sums.index(max(sums))
    return PeakWindowOut(
        start_hour=start,
        end_hour=start + PEAK_SLOT_HOURS,
        pct=(200 * sums[start] + total) // (2 * total),
    )


def _mix(session: Session, season_id: int, user_id: int) -> _Mix:
    """Code breakdowns, weight, xp and GPS coverage from one grouped scan."""
    has_position = PoopEntry.lat.is_not(None)
    unresolved = and_(has_position, PoopEntry.city_id.is_(None))
    rows = session.execute(
        select(
            PoopEntry.consistency,
            PoopEntry.size,
            PoopEntry.shape,
            has_position,
            unresolved,
            func.count(),
            func.sum(PoopEntry.weight_g),
            func.sum(PoopEntry.xp_awarded),
        )
        .where(*_mine(season_id, user_id))
        .group_by(PoopEntry.consistency, PoopEntry.size, PoopEntry.shape, has_position, unresolved)
    ).all()
    mix = _Mix()
    for consistency, size, shape, positioned, no_city, n, weight, xp in rows:
        mix.consistency[consistency] += n
        mix.size[size] += n
        mix.shape[shape] += n
        mix.entries += n
        mix.weight_g += weight
        mix.xp += xp
        mix.with_position += n if positioned else 0
        mix.unresolved += n if no_city else 0
    return mix


def _ranked(
    counts: Mapping[str | None, int], known: Mapping[str, object]
) -> list[BulletinCountOut]:
    """Most used first; null and codes the season does not define merge into a last bucket."""
    listed = sorted(
        ((c, n) for c, n in counts.items() if c in known), key=lambda cn: (-cn[1], cn[0])
    )
    other = sum(n for c, n in counts.items() if c not in known)
    return [BulletinCountOut(code=c, n=n) for c, n in listed] + (
        [BulletinCountOut(code=None, n=other)] if other else []
    )


def _metro_cities(session: Session, season_id: int, user_id: int) -> list[CityCountOut]:
    """The user's cities, one per metro (`services.metro`): counts summed, dates merged. Most
    visited first."""
    rows = session.execute(
        select(
            PoopEntry.city_id,
            func.count(),
            func.min(PoopEntry.local_date),
            func.max(PoopEntry.local_date),
        )
        .where(*_mine(season_id, user_id), PoopEntry.city_id.is_not(None))
        .group_by(PoopEntry.city_id)
    ).all()
    metros = metros_of(session, {city_id for city_id, *_ in rows})
    merged: dict[int, CityCountOut] = {}
    for city_id, n, first_date, last_date in rows:
        metro = metros.get(city_id)
        if metro is None:
            continue
        seen = merged.get(metro.geoname_id)
        merged[metro.geoname_id] = CityCountOut(
            geoname_id=metro.geoname_id,
            name=metro.name,
            country_code=metro.country_code,
            n=n + (seen.n if seen else 0),
            first_date=min(first_date, seen.first_date) if seen else first_date,
            last_date=max(last_date, seen.last_date) if seen else last_date,
        )
    return sorted(merged.values(), key=lambda c: (-c.n, c.name, c.geoname_id))


def _places(
    session: Session, cfg: SeasonConfig, season: Season, user_id: int, mix: _Mix
) -> PlacesOut:
    countries = session.execute(
        select(PoopEntry.country_code, func.count().label("n"))
        .where(*_mine(season.id, user_id), PoopEntry.country_code.is_not(None))
        .group_by(PoopEntry.country_code)
        .order_by(func.count().desc(), PoopEntry.country_code)
    ).all()
    cities = _metro_cities(session, season.id, user_id)
    return PlacesOut(
        with_position=mix.with_position,
        without_position=mix.entries - mix.with_position,
        unresolved=mix.unresolved,
        countries=[CountryCountOut(code=code, n=n) for code, n in countries],
        cities=cities[:CITIES_LIMIT],
        countries_count=len(countries),
        cities_count=len(cities),
        next_trophy=_next_trophy(session, cfg, season.id, user_id, len(countries)),
    )


def _next_trophy(
    session: Session, cfg: SeasonConfig, season_id: int, user_id: int, have: int
) -> NextTrophyOut | None:
    """The nearest country trophy still locked; the last one when all are held. Null if the
    season has no country trophies (the 2026 results are frozen)."""
    ladder = sorted(
        (a for a in cfg.achievements if a.condition.type == COUNTRIES_CONDITION and a.supported),
        key=lambda a: a.condition.count,
    )
    if not ladder:
        return None
    held = set(
        session.scalars(
            select(UserAchievement.code).where(
                UserAchievement.user_id == user_id,
                UserAchievement.season_id == season_id,
                UserAchievement.code.in_([a.code for a in ladder]),
            )
        )
    )
    pick = next((a for a in ladder if a.code not in held), ladder[-1])
    return NextTrophyOut(
        code=pick.code,
        title=pick.title,
        have=have,
        target=pick.condition.count,
        unlocked=pick.code in held,
    )


def _streak(
    session: Session, season_id: int, user_id: int, last_gap: dt.date | None
) -> BulletinStreakOut:
    row = session.execute(
        select(UserSeasonStats.streak_cur, UserSeasonStats.streak_max).where(
            UserSeasonStats.user_id == user_id, UserSeasonStats.season_id == season_id
        )
    ).one_or_none()
    current, record = (row.streak_cur, row.streak_max) if row else (0, 0)
    return BulletinStreakOut(current=current, record=record, last_gap=last_gap)


def _average(total: int, entries: int) -> float:
    return round(total / entries, AVERAGE_DECIMALS) if entries else 0.0


def bulletin(session: Session, user_id: int, season: Season, now: dt.datetime) -> BulletinOut:
    """The caller's stats over `season` (live entries, Europe/Rome). Read-only.

    A handful of grouped scans: the cost does not grow with the number of days or entries.
    """
    cfg = load_season_config(season.year)
    period = _period(session, season, now)
    hours, weekdays, per_day = _calendar(session, season.id, user_id)
    mix = _mix(session, season.id, user_id)
    window = _window(session, cfg, season.id, user_id, period, running=season.ends_at > now)
    busiest = min(per_day.items(), key=lambda kv: (-kv[1], kv[0]), default=None)
    return BulletinOut(
        season=season.year,
        period_from=period.first,
        period_to=period.last,
        days_in_period=period.days,
        regularity=window.regularity,
        streak=_streak(session, season.id, user_id, window.last_gap),
        totals=BulletinTotalsOut(
            entries=mix.entries,
            active_days=len(per_day),
            per_day=_average(mix.entries, period.days),
            weight_g=mix.weight_g,
            weight_per_entry_g=_average(mix.weight_g, mix.entries),
            xp=mix.xp,
            xp_per_entry=_average(mix.xp, mix.entries),
            max_in_day=busiest[1] if busiest else 0,
            max_in_day_date=busiest[0] if busiest else None,
        ),
        consistency=_ranked(mix.consistency, cfg.consistency),
        size=_ranked(mix.size, cfg.size),
        shape=_ranked(mix.shape, cfg.shape),
        hours=hours,
        weekdays=weekdays,
        peak_hour=peak_hour_of(hours),
        peak_window=peak_window_of(hours),
        places=_places(session, cfg, season, user_id, mix),
    )
