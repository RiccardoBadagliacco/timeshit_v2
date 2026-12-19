"""The award on stage, read from the database by the same code the Wall uses."""

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager

from sqlalchemy.orm import Session

from app.awards import awards_for
from app.awards.service import rank_award
from app.bot.formatting import NAME_MAX, clean, display_name
from app.oscar.hub import Nominee, Show
from app.services.seasons import SeasonNotFound, season_by_year

logger = logging.getLogger(__name__)

SessionFactory = Callable[[], AbstractContextManager[Session]]
ShowLoader = Callable[[int, str], Show | None]


def person_name(first_name: str | None, username: str | None) -> str:
    return clean(display_name(first_name, username), NAME_MAX)


def load_show(session: Session, year: int, code: str) -> Show | None:
    """Every podium entry of one award (ties included); None if there is nothing to present."""
    awards = awards_for(year)
    if awards is None:
        return None
    try:
        season = season_by_year(session, year)
    except SeasonNotFound:
        return None
    ranked = rank_award(session, season, awards, code)
    if ranked is None:
        return None
    nominees = tuple(
        Nominee(
            user_id=user_id,
            name=person_name(ranked.players[user_id].first_name, ranked.players[user_id].username),
            photo_url=ranked.players[user_id].photo_url,
            display=ranked.award.fmt(value.value),
            rank=place.rank,
            winner=place.rank == 1,
        )
        for place in ranked.podium
        for user_id, value in place.entries
    )
    if not nominees:
        return None
    award = ranked.award
    return Show(
        season=year,
        code=award.code,
        title=award.title,
        icon=award.icon,
        subtitle=award.subtitle,
        nominees=nominees,
    )


def make_loader(factory: SessionFactory) -> ShowLoader:
    """A loader for the worker thread: its own short-lived session, never held across awaits."""

    def load(year: int, code: str) -> Show | None:
        try:
            with factory() as session:
                return load_show(session, year, code)
        except Exception as exc:
            # Names and figures must not reach the logs, so only the exception class does.
            logger.error("oscar present failed: %s", type(exc).__name__)
            return None

    return load
