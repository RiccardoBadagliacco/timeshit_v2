"""Builders shared by the challenge tests (a plain module: tests/services has no package)."""

import datetime as dt
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AppUser, ChallengeMember, ChallengeWeek, PoopEntry, Season

ROME = ZoneInfo("Europe/Rome")
UTC = dt.UTC

# Winter and summer Mondays of 2027: local hours map to UTC differently in each.
WINTER_MONDAY = dt.date(2027, 2, 1)
SUMMER_MONDAY = dt.date(2027, 7, 5)


def at(day: dt.date, hour: int = 12, minute: int = 0) -> dt.datetime:
    return dt.datetime(day.year, day.month, day.day, hour, minute, tzinfo=ROME)


def season_of(session: Session, year: int) -> Season:
    return session.scalars(select(Season).where(Season.year == year)).one()


def make_member(session: Session, telegram_id: int, *, is_member: bool = True) -> AppUser:
    user = AppUser(telegram_id=telegram_id, is_member=is_member)
    session.add(user)
    session.flush()
    return user


def log(session: Session, user: AppUser, when: dt.datetime) -> PoopEntry:
    year = when.astimezone(ROME).year
    entry = PoopEntry(
        user_id=user.id,
        season_id=season_of(session, year).id,
        occurred_at=when,
        consistency="normale",
        size="media",
        location="casa",
        xp_awarded=10,
        weight_g=180,
    )
    session.add(entry)
    session.flush()
    return entry


def seed_habit(
    session: Session, user: AppUser, monday: dt.date, hour: int, minute: int = 0, days: int = 3
) -> None:
    """A few days of first logs at this time, early in the 28 days before the week."""
    for i in range(days):
        log(session, user, at(monday - dt.timedelta(days=20 - i), hour, minute))


def roster_of(session: Session, year: int, week_start: dt.date) -> dict[int, str]:
    rows = session.execute(
        select(ChallengeMember.user_id, ChallengeMember.team)
        .join(ChallengeWeek, ChallengeWeek.id == ChallengeMember.week_id)
        .join(Season, Season.id == ChallengeWeek.season_id)
        .where(Season.year == year, ChallengeWeek.week_start == week_start)
    )
    return {user_id: team for user_id, team in rows}


def week_row(session: Session, year: int, week_start: dt.date) -> ChallengeWeek | None:
    return session.scalars(
        select(ChallengeWeek)
        .join(Season, Season.id == ChallengeWeek.season_id)
        .where(Season.year == year, ChallengeWeek.week_start == week_start)
        .execution_options(populate_existing=True)
    ).one_or_none()
