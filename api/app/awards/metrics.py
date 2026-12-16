"""Metric functions of the Wall of WC: every figure is read from the database on each request.

A metric takes the session and the season row and returns {user_id: MetricValue} for the users it
has something to say about; who is eligible and who makes the podium is decided by `ranking`.
Soft-deleted entries never count.
"""

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from math import isfinite

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.models import PoopEntry, Season, UserAchievement, UserSeasonStats
from app.services.arena import kg_of
from app.services.bulletin import circular_spread_min, minute_of_day
from app.services.metro import metros_of

RATIO_DECIMALS = 4
MINUTES_IN_HOUR = 60
MIN_LOGS_FOR_SPREAD = 2


@dataclass(frozen=True, slots=True)
class MetricValue:
    value: float
    detail: tuple[str, ...] = ()


Metric = Callable[[Session, Season], dict[int, MetricValue]]


def _live(season: Season) -> tuple[ColumnElement[bool], ...]:
    return PoopEntry.season_id == season.id, PoopEntry.deleted_at.is_(None)


def count_where(*conditions: ColumnElement[bool]) -> Metric:
    def metric(session: Session, season: Season) -> dict[int, MetricValue]:
        rows = session.execute(
            select(PoopEntry.user_id, func.count())
            .where(*_live(season), *conditions)
            .group_by(PoopEntry.user_id)
        )
        return {user_id: MetricValue(float(n)) for user_id, n in rows}

    return metric


def percent_where(*conditions: ColumnElement[bool]) -> Metric:
    """Share, in percent, of a user's live entries that satisfy every condition."""

    def metric(session: Session, season: Season) -> dict[int, MetricValue]:
        rows = session.execute(
            select(PoopEntry.user_id, func.count().filter(*conditions), func.count())
            .where(*_live(season))
            .group_by(PoopEntry.user_id)
        )
        return {
            user_id: MetricValue(round(100 * hits / total, RATIO_DECIMALS))
            for user_id, hits, total in rows
        }

    return metric


def total_kg(session: Session, season: Season) -> dict[int, MetricValue]:
    rows = session.execute(
        select(PoopEntry.user_id, func.sum(PoopEntry.weight_g))
        .where(*_live(season))
        .group_by(PoopEntry.user_id)
    )
    return {user_id: MetricValue(kg_of(int(grams))) for user_id, grams in rows}


def streak_max(session: Session, season: Season) -> dict[int, MetricValue]:
    rows = session.execute(
        select(UserSeasonStats.user_id, UserSeasonStats.streak_max).where(
            UserSeasonStats.season_id == season.id
        )
    )
    return {user_id: MetricValue(float(streak)) for user_id, streak in rows}


def achievements_unlocked(session: Session, season: Season) -> dict[int, MetricValue]:
    rows = session.execute(
        select(UserAchievement.user_id, func.count())
        .where(UserAchievement.season_id == season.id)
        .group_by(UserAchievement.user_id)
    )
    return {user_id: MetricValue(float(n)) for user_id, n in rows}


def time_spread_hours(session: Session, season: Season) -> dict[int, MetricValue]:
    """Circular standard deviation of the local clock time of a user's entries, in hours."""
    rows = session.execute(select(PoopEntry.user_id, minute_of_day()).where(*_live(season)))
    minutes: defaultdict[int, list[int]] = defaultdict(list)
    for user_id, minute in rows:
        minutes[user_id].append(minute)
    spreads = {
        user_id: circular_spread_min(day_minutes) / MINUTES_IN_HOUR
        for user_id, day_minutes in minutes.items()
        if len(day_minutes) >= MIN_LOGS_FOR_SPREAD
    }
    return {
        user_id: MetricValue(abs(round(hours, RATIO_DECIMALS)))
        for user_id, hours in spreads.items()
        if isfinite(hours)
    }


def _distinct_places(rows: Iterable[tuple[int, str, int]]) -> dict[int, MetricValue]:
    """(user, place, logs) rows to the number of places per user, most visited first in detail."""
    visited: defaultdict[int, list[tuple[str, int]]] = defaultdict(list)
    for user_id, place, logs in rows:
        visited[user_id].append((place, logs))
    result: dict[int, MetricValue] = {}
    for user_id, places in visited.items():
        places.sort(key=lambda p: (-p[1], p[0]))
        result[user_id] = MetricValue(float(len(places)), tuple(name for name, _ in places))
    return result


def countries(session: Session, season: Season) -> dict[int, MetricValue]:
    rows = session.execute(
        select(PoopEntry.user_id, PoopEntry.country_code, func.count())
        .where(*_live(season), PoopEntry.country_code.is_not(None))
        .group_by(PoopEntry.user_id, PoopEntry.country_code)
    )
    return _distinct_places(rows)


def cities(session: Session, season: Season) -> dict[int, MetricValue]:
    """Distinct real cities per user: a suburb or nearby town counts as its metro (`services.metro`)
    and the places are named after the metro."""
    rows = session.execute(
        select(PoopEntry.user_id, PoopEntry.city_id, func.count())
        .where(*_live(season), PoopEntry.city_id.is_not(None))
        .group_by(PoopEntry.user_id, PoopEntry.city_id)
    ).all()
    metros = metros_of(session, {city_id for _, city_id, _ in rows})
    logs: defaultdict[tuple[int, int], int] = defaultdict(int)
    for user_id, city_id, n in rows:
        if city_id in metros:
            logs[user_id, metros[city_id].geoname_id] += n
    names = {metro.geoname_id: metro.name for metro in metros.values()}
    return _distinct_places(
        (user_id, names[metro_id], n) for (user_id, metro_id), n in logs.items()
    )


logs_by_user = count_where()
