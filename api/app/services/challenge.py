from __future__ import annotations

import datetime as dt
import math
from collections import defaultdict
from dataclasses import dataclass
from statistics import median
from typing import Any

from sqlalchemy import Integer, and_, cast, delete, exists, func, select, text, true, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models import (
    AppUser,
    ChallengeMember,
    ChallengeWeek,
    Outbox,
    PoopEntry,
    Season,
)
from app.schemas.challenge import ChallengeOut, ChallengeTeamOut, ChallengeWinner, TeamKey
from app.services.reminder_rules import ROME
from app.services.wrapped import LOCAL_TZ

KIND = "fasce"
TITLE = "Sfida della settimana"
RULE = "Vince chi registra più log fuori dalla propria fascia oraria."
TEAM_NAMES: dict[TeamKey, str] = {"a": "Squadra Mattinieri", "b": "Squadra Nottambuli"}

# The Mattinieri own the morning band and score outside it; the Nottambuli score inside it.
MORNING_FROM = 5
AFTERNOON_FROM = 13

PRIOR_DAYS = 28
ANNOUNCE_AT = dt.time(9, 0)

CHALLENGE_STARTED = "challenge_started"
CHALLENGE_CLOSED = "challenge_closed"

# First int4 of the two-key advisory lock form: (namespace, week id), or (namespace, 0) for the
# whole rollover. Apart from the single-bigint key of app.db_locks and the per-user locks.
LOCK_NAMESPACE = 0x43484C47


def _local_day(at: dt.datetime) -> dt.date:
    return at.astimezone(ROME).date()


def season_days(season: Season) -> tuple[dt.date, dt.date]:
    """First and last local day of the season."""
    first = _local_day(season.starts_at)
    last = (season.ends_at.astimezone(ROME) - dt.timedelta(microseconds=1)).date()
    return first, last


def week_around(day: dt.date, season: Season) -> tuple[dt.date, dt.date]:
    """Monday to Sunday around `day`, clipped to the season."""
    first, last = season_days(season)
    monday = day - dt.timedelta(days=day.weekday())
    return max(monday, first), min(monday + dt.timedelta(days=6), last)


def normalised_scores(raw_a: int, raw_b: int, size_a: int, size_b: int) -> tuple[int, int]:
    """The smaller team's total scaled by big/small, rounded half up; equal sizes pass through."""
    if size_a == size_b or 0 in (size_a, size_b):
        return raw_a, raw_b

    def scale(raw: int, big: int, small: int) -> int:
        return (2 * raw * big + small) // (2 * small)

    if size_a < size_b:
        return scale(raw_a, size_b, size_a), raw_b
    return raw_a, scale(raw_b, size_a, size_b)


def _winner(score_a: int, score_b: int) -> ChallengeWinner:
    return "a" if score_a > score_b else "b" if score_b > score_a else "draw"


@dataclass(frozen=True, slots=True)
class _Tally:
    """Who is counted this week and what each of them scored; internal ids stay in here."""

    team_of: dict[int, str]
    points: dict[int, int]

    def size(self, team: str) -> int:
        return sum(1 for t in self.team_of.values() if t == team)

    @property
    def viable(self) -> bool:
        return self.size("a") > 0 and self.size("b") > 0

    def scores(self) -> tuple[int, int]:
        raw = {"a": 0, "b": 0}
        for user_id, team in self.team_of.items():
            raw[team] += self.points[user_id]
        return normalised_scores(raw["a"], raw["b"], self.size("a"), self.size("b"))


def _tally(session: Session, week: ChallengeWeek, *, members_only: bool) -> _Tally:
    hour = cast(func.extract("hour", func.timezone(LOCAL_TZ, PoopEntry.occurred_at)), Integer)
    in_morning = and_(hour >= MORNING_FROM, hour < AFTERNOON_FROM)
    rows = session.execute(
        select(
            ChallengeMember.user_id,
            ChallengeMember.team,
            func.count(PoopEntry.id).filter(in_morning).label("morning"),
            func.count(PoopEntry.id).filter(~in_morning).label("outside"),
        )
        .join(AppUser, AppUser.id == ChallengeMember.user_id)
        .outerjoin(
            PoopEntry,
            and_(
                PoopEntry.user_id == ChallengeMember.user_id,
                PoopEntry.season_id == week.season_id,
                PoopEntry.local_date.between(week.week_start, week.week_end),
                PoopEntry.deleted_at.is_(None),
            ),
        )
        .where(
            ChallengeMember.week_id == week.id,
            AppUser.is_member.is_(True) if members_only else true(),
        )
        .group_by(ChallengeMember.user_id, ChallengeMember.team)
    ).all()
    return _Tally(
        team_of={r.user_id: r.team for r in rows},
        points={r.user_id: r.outside if r.team == "a" else r.morning for r in rows},
    )


def _ensure_week(
    session: Session, season: Season, week_start: dt.date, week_end: dt.date
) -> ChallengeWeek:
    session.execute(
        pg_insert(ChallengeWeek)
        .values(
            season_id=season.id,
            week_start=week_start,
            week_end=week_end,
            kind=KIND,
            team_a=TEAM_NAMES["a"],
            team_b=TEAM_NAMES["b"],
            status="active",
        )
        .on_conflict_do_nothing(index_elements=["season_id", "week_start"])
    )
    return session.scalars(
        select(ChallengeWeek)
        .where(ChallengeWeek.season_id == season.id, ChallengeWeek.week_start == week_start)
        .execution_options(populate_existing=True)
    ).one()


def _first_logs(
    session: Session, season: Season, lo: dt.date, hi: dt.date
) -> dict[int, dict[dt.date, int]]:
    """Current members' first log of each local day in [lo, hi], as minutes after midnight."""
    local = func.timezone(LOCAL_TZ, PoopEntry.occurred_at)
    minute = cast(func.extract("hour", local), Integer) * 60 + cast(
        func.extract("minute", local), Integer
    )
    nearby = select(Season.id).where(Season.year.in_((season.year - 1, season.year)))
    rows = session.execute(
        select(PoopEntry.user_id, PoopEntry.local_date, func.min(minute))
        .join(AppUser, AppUser.id == PoopEntry.user_id)
        .where(
            AppUser.is_member.is_(True),
            PoopEntry.season_id.in_(nearby),
            PoopEntry.local_date.between(lo, hi),
            PoopEntry.deleted_at.is_(None),
        )
        .group_by(PoopEntry.user_id, PoopEntry.local_date)
    )
    days: dict[int, dict[dt.date, int]] = defaultdict(dict)
    for user_id, day, first_minute in rows:
        days[user_id][day] = first_minute
    return days


def _lock_week(session: Session, week: ChallengeWeek, *, wait: bool) -> bool:
    key = {"ns": LOCK_NAMESPACE, "week": week.id}
    args = "CAST(:ns AS integer), CAST(:week AS integer)"
    if wait:
        session.execute(text(f"SELECT pg_advisory_xact_lock({args})"), key)
        return True
    return bool(session.scalar(text(f"SELECT pg_try_advisory_xact_lock({args})"), key))


def _sync_roster(
    session: Session, week: ChallengeWeek, season: Season, *, wait: bool = False
) -> bool:
    """Persist who plays on which team; idempotent and safe to call on every read.

    An empty roster is split by median first-log time over the 28 days before the week. Whoever
    shows up afterwards, or has no such history, joins the smaller team (a tie goes to the
    Mattinieri), which makes players without data alternate.

    Readers do not wait for the week lock: when somebody else is syncing, this returns False and
    leaves the roster alone, the next read catches up. The scheduler waits, as closing a week on
    a stale roster would freeze a wrong score.
    """
    if not _lock_week(session, week, wait=wait):
        return False
    roster: dict[int, str] = {
        user_id: team
        for user_id, team in session.execute(
            select(ChallengeMember.user_id, ChallengeMember.team).where(
                ChallengeMember.week_id == week.id
            )
        )
    }
    days = _first_logs(
        session, season, week.week_start - dt.timedelta(days=PRIOR_DAYS), week.week_end
    )
    prior = {
        user_id: minutes
        for user_id, logged in days.items()
        if (minutes := [m for d, m in logged.items() if d < week.week_start])
    }

    placed: dict[int, str] = {}
    if not roster:
        ranked = sorted(prior, key=lambda u: (median(prior[u]), u))
        cut = math.ceil(len(ranked) / 2)
        placed = {u: "a" if i < cut else "b" for i, u in enumerate(ranked)}
    counts = {"a": 0, "b": 0}
    for team in (*roster.values(), *placed.values()):
        counts[team] += 1
    for user_id in sorted(days.keys() - roster.keys() - placed.keys()):
        team = "a" if counts["a"] <= counts["b"] else "b"
        placed[user_id] = team
        counts[team] += 1

    if placed:
        session.execute(
            pg_insert(ChallengeMember)
            .values([{"week_id": week.id, "user_id": u, "team": t} for u, t in placed.items()])
            .on_conflict_do_nothing()
        )
    return True


def _team(key: TeamKey, name: str, score: int, size: int, mine: str | None) -> ChallengeTeamOut:
    return ChallengeTeamOut(key=key, name=name, score=score, size=size, mine=mine == key)


def _present(
    week: ChallengeWeek,
    *,
    scores: tuple[int, int],
    sizes: tuple[int, int],
    mine: str | None,
    status: str,
    winner: str | None,
) -> ChallengeOut:
    return ChallengeOut(
        week_start=week.week_start,
        week_end=week.week_end,
        kind=week.kind,
        status=status,
        title=TITLE,
        rule=RULE,
        teams=[
            _team("a", week.team_a, scores[0], sizes[0], mine),
            _team("b", week.team_b, scores[1], sizes[1], mine),
        ],
        winner=winner,
    )


def _live(
    session: Session, user_id: int, week: ChallengeWeek, *, members_only: bool, ended: bool
) -> ChallengeOut | None:
    tally = _tally(session, week, members_only=members_only)
    if not tally.viable:
        return None
    scores = tally.scores()
    return _present(
        week,
        scores=scores,
        sizes=(tally.size("a"), tally.size("b")),
        mine=tally.team_of.get(user_id),
        status="closed" if ended else "active",
        winner=_winner(*scores) if ended else None,
    )


def _frozen(session: Session, user_id: int, rows: list[ChallengeWeek]) -> list[ChallengeOut]:
    teams = session.execute(
        select(
            ChallengeMember.week_id,
            ChallengeMember.team,
            func.count(),
            func.bool_or(ChallengeMember.user_id == user_id),
        )
        .where(ChallengeMember.week_id.in_([w.id for w in rows]))
        .group_by(ChallengeMember.week_id, ChallengeMember.team)
    )
    sizes: dict[int, dict[str, int]] = defaultdict(lambda: {"a": 0, "b": 0})
    mine: dict[int, str] = {}
    for week_id, team, n, is_mine in teams:
        sizes[week_id][team] = n
        if is_mine:
            mine[week_id] = team
    return [
        _present(
            w,
            scores=(w.score_a or 0, w.score_b or 0),
            sizes=(sizes[w.id]["a"], sizes[w.id]["b"]),
            mine=mine.get(w.id),
            status="closed",
            winner=w.winner,
        )
        for w in rows
    ]


def plays_now(season: Season, now: dt.datetime) -> bool:
    """True when `current` may write for this season: it is the running one."""
    return season.starts_at <= now < season.ends_at


def current(
    session: Session, user_id: int, season: Season, now: dt.datetime, *, writable: bool = True
) -> ChallengeOut | None:
    """The week in progress for the running season, the last one for an archived season.

    Creates the week row on first read (INSERT ... ON CONFLICT DO NOTHING) so the screen works
    even when the scheduler is down, and enrols whoever started playing since. The caller commits
    and, when it passes `writable=True`, holds the shared app-write lock. With `writable=False`
    nothing is written: the week is shown as stored, or not at all if it has no row yet.
    None for a future season, when the season has no challenge week and when fewer than two
    players, one per team, take part. An archived season is read-only.
    """
    if now < season.starts_at:
        return None
    if now >= season.ends_at:
        return _last_week(session, user_id, season)
    week_start, week_end = week_around(_local_day(now), season)
    if writable:
        week = _ensure_week(session, season, week_start, week_end)
        _sync_roster(session, week, season)
    else:
        week = session.scalars(
            select(ChallengeWeek).where(
                ChallengeWeek.season_id == season.id, ChallengeWeek.week_start == week_start
            )
        ).one_or_none()
        if week is None:
            return None
    return _live(session, user_id, week, members_only=True, ended=False)


def _last_week(session: Session, user_id: int, season: Season) -> ChallengeOut | None:
    week = session.scalars(
        select(ChallengeWeek)
        .where(ChallengeWeek.season_id == season.id)
        .order_by(ChallengeWeek.week_start.desc())
        .limit(1)
    ).one_or_none()
    if week is None:
        return None
    if week.status == "closed":
        return _frozen(session, user_id, [week])[0]
    return _live(session, user_id, week, members_only=False, ended=True)


def weeks(session: Session, user_id: int, season: Season, now: dt.datetime) -> list[ChallengeOut]:
    """The closed weeks of the season, newest first: the archive."""
    rows = list(
        session.scalars(
            select(ChallengeWeek)
            .where(ChallengeWeek.season_id == season.id, ChallengeWeek.status == "closed")
            .order_by(ChallengeWeek.week_start.desc())
        )
    )
    return _frozen(session, user_id, rows) if rows else []


def _announce_at(day: dt.date, now: dt.datetime) -> dt.datetime:
    """09:00 of `day`, or the next 09:00 if that is already past: never a message in the night."""
    local = now.astimezone(ROME)
    today_nine = dt.datetime.combine(local.date(), ANNOUNCE_AT, tzinfo=ROME)
    next_nine = (
        today_nine
        if local <= today_nine
        else dt.datetime.combine(local.date() + dt.timedelta(days=1), ANNOUNCE_AT, tzinfo=ROME)
    )
    return max(dt.datetime.combine(day, ANNOUNCE_AT, tzinfo=ROME), next_nine)


def _payload(
    season: Season,
    week: ChallengeWeek,
    scores: tuple[int, int] | None,
    winner: ChallengeWinner | None,
) -> dict[str, Any]:
    return {
        "season_year": season.year,
        "week_start": week.week_start.isoformat(),
        "week_end": week.week_end.isoformat(),
        "team_a": week.team_a,
        "team_b": week.team_b,
        "score_a": scores[0] if scores else None,
        "score_b": scores[1] if scores else None,
        "winner": winner,
    }


def _close(session: Session, week: ChallengeWeek, season: Season, now: dt.datetime) -> None:
    members_only = season.ends_at > now
    _sync_roster(session, week, season, wait=True)
    tally = _tally(session, week, members_only=members_only)
    if not tally.viable:
        session.execute(
            delete(ChallengeWeek)
            .where(ChallengeWeek.id == week.id, ChallengeWeek.status == "active")
            .execution_options(synchronize_session=False)
        )
        session.expunge(week)
        return
    scores = tally.scores()
    winner = _winner(*scores)
    transitioned = session.execute(
        update(ChallengeWeek)
        .where(ChallengeWeek.id == week.id, ChallengeWeek.status == "active")
        .values(status="closed", score_a=scores[0], score_b=scores[1], winner=winner, closed_at=now)
        .returning(ChallengeWeek.id)
        .execution_options(synchronize_session=False)
    ).first()
    session.expire(week)
    if transitioned is None:
        return
    session.execute(
        update(ChallengeMember),
        [{"week_id": week.id, "user_id": u, "points": p} for u, p in tally.points.items()],
    )
    if members_only:
        session.execute(
            delete(ChallengeMember).where(
                ChallengeMember.week_id == week.id,
                ChallengeMember.user_id.not_in(list(tally.points)),
            )
        )
    session.add(
        Outbox(
            kind=CHALLENGE_CLOSED,
            payload=_payload(season, week, scores, winner),
            next_attempt_at=_announce_at(week.week_end + dt.timedelta(days=1), now),
        )
    )


def _open_week(session: Session, season: Season, now: dt.datetime) -> None:
    week_start, week_end = week_around(_local_day(now), season)
    week = _ensure_week(session, season, week_start, week_end)
    _sync_roster(session, week, season, wait=True)
    if not _tally(session, week, members_only=True).viable:
        return
    announced = session.scalar(
        select(
            exists().where(
                Outbox.kind == CHALLENGE_STARTED,
                Outbox.payload.contains(
                    {"season_year": season.year, "week_start": week_start.isoformat()}
                ),
            )
        )
    )
    if not announced:
        session.add(
            Outbox(
                kind=CHALLENGE_STARTED,
                payload=_payload(season, week, None, None),
                next_attempt_at=_announce_at(week_start, now),
            )
        )


def rollover(session: Session, now: dt.datetime) -> None:
    """Close the finished weeks (freeze scores, points and winner), open the current one.

    Each closed week queues one group message and the new week another, both sent at 09:00 of the
    day the new week starts, or at the next 09:00 when the run is late. The scheduler runs it every
    day, so a missed run is made up for and a week that starts mid-season (1 January) is opened
    the day it starts. Running it again changes nothing: a week closes through a single
    UPDATE ... WHERE status = 'active' and the opening is probed in the outbox.
    Called by the scheduler; the caller owns commit/rollback.
    """
    session.execute(
        text("SELECT pg_advisory_xact_lock(CAST(:ns AS integer), 0)"), {"ns": LOCK_NAMESPACE}
    )
    ended = session.execute(
        select(ChallengeWeek, Season)
        .join(Season, Season.id == ChallengeWeek.season_id)
        .where(ChallengeWeek.status == "active", ChallengeWeek.week_end < _local_day(now))
        .order_by(ChallengeWeek.week_start, ChallengeWeek.id)
    ).all()
    for week, season in ended:
        _close(session, week, season, now)

    running = session.scalars(
        select(Season).where(Season.starts_at <= now, Season.ends_at > now).order_by(Season.year)
    ).all()
    for season in running:
        _open_week(session, season, now)
