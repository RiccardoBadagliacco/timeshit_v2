from __future__ import annotations

import datetime as dt

from sqlalchemy.orm import Session

from app.models import Season
from app.schemas.challenge import ChallengeOut


def current(
    session: Session, user_id: int, season: Season, now: dt.datetime
) -> ChallengeOut | None:
    """The week in progress for the running season, the last one for an archived season.

    Creates the week row on first read (INSERT ... ON CONFLICT DO NOTHING) so the screen works
    even when the scheduler is down. None when the season has no challenge week.
    """
    raise NotImplementedError


def weeks(session: Session, user_id: int, season: Season, now: dt.datetime) -> list[ChallengeOut]:
    """Every week of the season, newest first: the archive."""
    raise NotImplementedError


def rollover(session: Session, now: dt.datetime) -> None:
    """Close the finished week (freeze scores, points and winner), open the next one.

    Called by the scheduler; the caller owns commit/rollback.
    """
    raise NotImplementedError
