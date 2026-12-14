from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.auth.deps import CurrentUser
from app.db import get_session
from app.gamification import load_season_config
from app.gamification.config import SeasonConfig, SeasonConfigNotFound
from app.models import PoopEntry, Season
from app.routes.deps_time import Now
from app.schemas.seasons import SeasonOut
from app.services.seasons import (
    SeasonNotFound,
    current_season,
    is_writable,
    list_seasons,
    resolve_season,
)

router = APIRouter(prefix="/seasons", tags=["seasons"])

SeasonParam = Annotated[int | None, Query(ge=2000, le=2100)]
DbSession = Annotated[Session, Depends(get_session)]


def season_not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="season_not_found")


def resolve_season_or_404(session: Session, year: int | None, now: datetime) -> Season:
    try:
        return resolve_season(session, year, now)
    except SeasonNotFound:
        raise season_not_found() from None


def load_config_or_404(year: int) -> SeasonConfig:
    try:
        return load_season_config(year)
    except SeasonConfigNotFound:
        raise season_not_found() from None


def _season_ids_with_data(session: Session, user_id: int, season_ids: list[int]) -> set[int]:
    # One EXISTS probe per season on (season_id, user_id, occurred_at) instead of a user-wide scan.
    has_entry = exists().where(
        PoopEntry.season_id == Season.id,
        PoopEntry.user_id == user_id,
        PoopEntry.deleted_at.is_(None),
    )
    return set(session.scalars(select(Season.id).where(Season.id.in_(season_ids), has_entry)))


def _present(seasons: list[Season], with_data: set[int], now: datetime) -> list[SeasonOut]:
    # is_current is the date window (same rule as current_season), kept apart from is_writable
    # so a future write grace period cannot change which season is "current".
    return [
        SeasonOut(
            year=s.year,
            starts_at=s.starts_at,
            ends_at=s.ends_at,
            is_current=s.starts_at <= now < s.ends_at,
            is_writable=is_writable(s, now),
            has_data_for_me=s.id in with_data,
        )
        for s in seasons
    ]


@router.get("", response_model=list[SeasonOut])
def get_seasons(user: CurrentUser, session: DbSession, now: Now) -> list[SeasonOut]:
    seasons = list_seasons(session)
    with_data = _season_ids_with_data(session, user.id, [s.id for s in seasons])
    return _present(seasons, with_data, now)


@router.get("/current", response_model=SeasonOut)
def get_current_season(user: CurrentUser, session: DbSession, now: Now) -> SeasonOut:
    try:
        season = current_season(session, now)
    except SeasonNotFound:
        raise season_not_found() from None
    with_data = _season_ids_with_data(session, user.id, [season.id])
    return _present([season], with_data, now)[0]
