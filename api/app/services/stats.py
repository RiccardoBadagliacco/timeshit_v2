"""The group's Stats page: aggregates over every live entry of a season, computed on each request.

A handful of grouped scans on `poop_entry`, none of them per user or per day, so the cost does not
grow with the size of the group. Only aggregates leave this module: notes, coordinates and internal
ids stay in the database. While the season runs, players who left the group are left out, as in the
Arena.
"""

from __future__ import annotations

import datetime as dt
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from sqlalchemy import ColumnElement, and_, func, select
from sqlalchemy.orm import Session

from app.models import AppUser, PoopEntry, Season, UserSeasonStats
from app.schemas.arena import PlayerOut
from app.schemas.stats import (
    DistributionOut,
    StatsCityOut,
    StatsCountryOut,
    StatsMonthOut,
    StatsOut,
    StatsPlayerOut,
    StatsRecordOut,
    StatsTotalsOut,
)
from app.services.arena import kg_of
from app.services.bulletin import (
    CITIES_LIMIT,
    DAYS_IN_WEEK,
    HOURS_IN_DAY,
    MINUTES_IN_DAY,
    NORMAL_CODE,
    local_hour,
    minute_of_day,
)
from app.services.bulletin import _period as season_period
from app.services.metro import metros_of

PCT_DECIMALS = 1
RATE_DECIMALS = 2
# The stats day starts at 05:00: a log at 03:40 is the end of a long night, not an early start.
DAY_STARTS_AT_MIN = 5 * 60


@dataclass(frozen=True, slots=True)
class _Player:
    user_id: int
    out: PlayerOut
    logs: int
    weight_g: int
    normal: int
    last_log: dt.date
    streak_max: int


def _scope(season: Season, members_only: bool) -> list[ColumnElement[bool]]:
    conditions = [PoopEntry.season_id == season.id, PoopEntry.deleted_at.is_(None)]
    if members_only:
        conditions.append(
            PoopEntry.user_id.in_(select(AppUser.id).where(AppUser.is_member.is_(True)))
        )
    return conditions


def _pct(part: int, whole: int) -> float:
    return round(100 * part / whole, PCT_DECIMALS) if whole else 0.0


def _players(session: Session, scope: list[ColumnElement[bool]]) -> list[_Player]:
    logs = func.count()
    grams = func.sum(PoopEntry.weight_g)
    rows = session.execute(
        select(
            AppUser.id,
            AppUser.handle,
            AppUser.username,
            AppUser.first_name,
            AppUser.photo_url,
            logs,
            grams,
            func.count().filter(PoopEntry.consistency == NORMAL_CODE),
            func.max(PoopEntry.local_date),
            func.coalesce(UserSeasonStats.streak_max, 0),
        )
        .select_from(PoopEntry)
        .join(AppUser, AppUser.id == PoopEntry.user_id)
        .outerjoin(
            UserSeasonStats,
            and_(
                UserSeasonStats.user_id == PoopEntry.user_id,
                UserSeasonStats.season_id == PoopEntry.season_id,
            ),
        )
        .where(*scope)
        .group_by(AppUser.id, UserSeasonStats.streak_max)
        .order_by(logs.desc(), grams.desc(), AppUser.id)
    )
    return [
        _Player(
            user_id=r[0],
            out=PlayerOut(handle=r[1], username=r[2], first_name=r[3], photo_url=r[4]),
            logs=r[5],
            weight_g=int(r[6]),
            normal=r[7],
            last_log=r[8],
            streak_max=r[9],
        )
        for r in rows
    ]


def _daily(session: Session, scope: list[ColumnElement[bool]]) -> dict[dt.date, tuple[int, int]]:
    """{local day: (logs, grams)}."""
    rows = session.execute(
        select(PoopEntry.local_date, func.count(), func.sum(PoopEntry.weight_g))
        .where(*scope)
        .group_by(PoopEntry.local_date)
    )
    return {day: (n, int(grams)) for day, n, grams in rows}


def _hours(session: Session, scope: list[ColumnElement[bool]]) -> list[int]:
    hour = local_hour()
    counts = dict(session.execute(select(hour, func.count()).where(*scope).group_by(hour)).all())
    return [counts.get(h, 0) for h in range(HOURS_IN_DAY)]


def _distributions(
    session: Session, scope: list[ColumnElement[bool]]
) -> tuple[list[DistributionOut], ...]:
    """consistency, size, location, shape from one scan; shape only counts logs that have one."""
    rows = session.execute(
        select(
            PoopEntry.consistency,
            PoopEntry.size,
            PoopEntry.location,
            PoopEntry.shape,
            func.count(),
        )
        .where(*scope)
        .group_by(PoopEntry.consistency, PoopEntry.size, PoopEntry.location, PoopEntry.shape)
    )
    consistency: Counter[str] = Counter()
    size: Counter[str] = Counter()
    location: Counter[str] = Counter()
    shape: Counter[str] = Counter()
    for c, s, place, form, n in rows:
        consistency[c] += n
        size[s] += n
        location[place] += n
        if form is not None:
            shape[form] += n
    return tuple(_distribution(counts) for counts in (consistency, size, location, shape))


def _distribution(counts: Mapping[str, int]) -> list[DistributionOut]:
    whole = sum(counts.values())
    return [
        DistributionOut(code=code, count=n, pct=_pct(n, whole))
        for code, n in sorted(counts.items(), key=lambda cn: (-cn[1], cn[0]))
    ]


def _countries(session: Session, scope: list[ColumnElement[bool]]) -> list[StatsCountryOut]:
    rows = session.execute(
        select(PoopEntry.country_code, func.count())
        .where(*scope, PoopEntry.country_code.is_not(None))
        .group_by(PoopEntry.country_code)
        .order_by(func.count().desc(), PoopEntry.country_code)
    )
    return [StatsCountryOut(code=code, count=n) for code, n in rows]


def _cities(session: Session, scope: list[ColumnElement[bool]]) -> list[StatsCityOut]:
    """Top cities, one per metro (`services.metro`): counts of its suburbs are summed."""
    rows = session.execute(
        select(PoopEntry.city_id, func.count())
        .where(*scope, PoopEntry.city_id.is_not(None))
        .group_by(PoopEntry.city_id)
    ).all()
    metros = metros_of(session, {city_id for city_id, _ in rows})
    merged: dict[int, list] = {}
    for city_id, n in rows:
        metro = metros.get(city_id)
        if metro is None:
            continue
        merged.setdefault(metro.geoname_id, [metro, 0])[1] += n
    ranked = sorted(merged.values(), key=lambda mn: (-mn[1], mn[0].name, mn[0].geoname_id))
    return [
        StatsCityOut(name=metro.name, country_code=metro.country_code, count=n)
        for metro, n in ranked[:CITIES_LIMIT]
    ]


def _months(daily: Mapping[dt.date, tuple[int, int]]) -> list[StatsMonthOut]:
    """Every month between the first and the last with a log, so a quiet month shows as zero."""
    logs: Counter[tuple[int, int]] = Counter()
    grams: Counter[tuple[int, int]] = Counter()
    for day, (n, g) in daily.items():
        logs[day.year, day.month] += n
        grams[day.year, day.month] += g
    if not logs:
        return []
    (year, month), (last_year, last_month) = min(logs), max(logs)
    months: list[StatsMonthOut] = []
    while (year, month) <= (last_year, last_month):
        months.append(
            StatsMonthOut(
                month=f"{year}-{month:02d}",
                logs=logs[year, month],
                kg=kg_of(grams[year, month]),
            )
        )
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


def _clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def _record(
    code: str,
    title: str,
    value: float,
    display: str,
    *,
    user: PlayerOut | None = None,
    date: dt.date | None = None,
) -> StatsRecordOut:
    return StatsRecordOut(
        code=code, title=title, user=user, value=value, display=display, date=date
    )


def _clock_record(
    session: Session,
    scope: list[ColumnElement[bool]],
    players: Mapping[int, PlayerOut],
    code: str,
    title: str,
    *,
    latest: bool,
) -> StatsRecordOut | None:
    # Ranked on a day that starts at 05:00, so 03:40 is later than 23:30; ties go to the first day.
    shifted = (minute_of_day() + (MINUTES_IN_DAY - DAY_STARTS_AT_MIN)) % MINUTES_IN_DAY
    row = session.execute(
        select(PoopEntry.user_id, PoopEntry.local_date, shifted)
        .where(*scope)
        .order_by(shifted.desc() if latest else shifted, PoopEntry.local_date, PoopEntry.user_id)
        .limit(1)
    ).one_or_none()
    if row is None:
        return None
    user_id, day, rank = row
    minute = (rank + DAY_STARTS_AT_MIN) % MINUTES_IN_DAY
    return _record(code, title, minute, _clock(minute), user=players[user_id], date=day)


def _records(
    session: Session,
    scope: list[ColumnElement[bool]],
    players: list[_Player],
    daily: Mapping[dt.date, tuple[int, int]],
    months: Iterable[StatsMonthOut],
) -> list[StatsRecordOut]:
    if not players:
        return []
    by_id = {p.user_id: p.out for p in players}
    records: list[StatsRecordOut] = []

    user_id, day, n = session.execute(
        select(PoopEntry.user_id, PoopEntry.local_date, func.count())
        .where(*scope)
        .group_by(PoopEntry.user_id, PoopEntry.local_date)
        .order_by(func.count().desc(), PoopEntry.local_date, PoopEntry.user_id)
        .limit(1)
    ).one()
    records.append(
        _record("most_in_a_day", "Più log in un giorno", n, str(n), user=by_id[user_id], date=day)
    )

    best_day, (day_logs, _) = min(daily.items(), key=lambda kv: (-kv[1][0], kv[0]))
    records.append(
        _record(
            "group_best_day", "Giornata record del gruppo", day_logs, str(day_logs), date=best_day
        )
    )

    best_month = min(months, key=lambda m: (-m.logs, m.month))
    records.append(
        _record(
            "best_month",
            "Mese più attivo",
            best_month.logs,
            str(best_month.logs),
            date=dt.date.fromisoformat(f"{best_month.month}-01"),
        )
    )

    for code, title, latest in (
        ("earliest", "Log più mattiniero", False),
        ("latest", "Log più notturno", True),
    ):
        record = _clock_record(session, scope, by_id, code, title, latest=latest)
        if record:
            records.append(record)

    streaker = min(players, key=lambda p: (-p.streak_max, -p.logs, p.user_id))
    if streaker.streak_max:
        records.append(
            _record(
                "longest_streak",
                "Serie più lunga",
                streaker.streak_max,
                str(streaker.streak_max),
                user=streaker.out,
            )
        )
    return records


def _half_up_div(part: int, whole: int) -> int:
    return (2 * part + whole) // (2 * whole)


def stats(session: Session, season: Season, now: dt.datetime) -> StatsOut:
    """The group's stats over `season` (live entries, Europe/Rome). Read-only."""
    scope = _scope(season, season.ends_at > now)
    players = _players(session, scope)
    daily = _daily(session, scope)
    total_logs = sum(n for n, _ in daily.values())
    total_g = sum(g for _, g in daily.values())
    days = season_period(session, season, now).days if total_logs else 1
    months = _months(daily)
    consistency, size, location, shape = _distributions(session, scope)
    weekdays = [0] * DAYS_IN_WEEK
    for day, (n, _) in daily.items():
        weekdays[day.weekday()] += n
    return StatsOut(
        season=season.year,
        as_of=max(daily, default=None),
        totals=StatsTotalsOut(
            logs=total_logs,
            kg=kg_of(total_g),
            players=len(players),
            active_days=len(daily),
            logs_per_day=round(total_logs / days, RATE_DECIMALS),
            avg_weight_g=_half_up_div(total_g, total_logs) if total_logs else 0,
        ),
        players=[
            StatsPlayerOut(
                user=p.out,
                logs=p.logs,
                kg=kg_of(p.weight_g),
                share_pct=_pct(p.logs, total_logs),
                logs_per_day=round(p.logs / days, RATE_DECIMALS),
                streak_max=p.streak_max,
                normal_pct=_pct(p.normal, p.logs),
                last_log=p.last_log,
            )
            for p in players
        ],
        consistency=consistency,
        size=size,
        location=location,
        shape=shape,
        by_hour=_hours(session, scope),
        by_weekday=weekdays,
        by_month=months,
        countries=_countries(session, scope),
        cities=_cities(session, scope),
        records=_records(session, scope, players, daily, months),
    )
