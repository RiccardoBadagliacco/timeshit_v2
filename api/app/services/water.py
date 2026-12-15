from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.gamification import load_season_config
from app.gamification.config import SeasonConfigNotFound
from app.models import WaterLog
from app.schemas.water import DEFAULT_GLASS_ML
from app.services.entries import SeasonClosed, begin_write
from app.services.reminder_rules import ROME
from app.services.seasons import SeasonNotFound, current_season

MAX_DAILY_ML = 10_000


class WaterLimitReached(Exception):
    code = "water_daily_limit"


class NothingToUndo(Exception):
    code = "nothing_to_undo"


@dataclass(frozen=True, slots=True)
class WaterDay:
    consumed_ml: int
    goal_ml: int

    @property
    def glasses(self) -> int:
        return self.consumed_ml // DEFAULT_GLASS_ML


def consumed_on(session: Session, user_id: int, now: dt.datetime) -> int:
    """Millilitres drunk on the Rome calendar day of `now` (served by the user/day index)."""
    return session.scalar(
        select(func.coalesce(func.sum(WaterLog.amount_ml), 0)).where(
            WaterLog.user_id == user_id,
            WaterLog.local_date == now.astimezone(ROME).date(),
        )
    )


def add_water(session: Session, user_id: int, amount_ml: int, now: dt.datetime) -> WaterDay:
    """Log one drink in the current season. The caller owns commit/rollback."""
    begin_write(session, user_id)
    try:
        season = current_season(session, now)
        cfg = load_season_config(season.year)
    except (SeasonNotFound, SeasonConfigNotFound):
        raise SeasonClosed from None

    # The per-user lock taken above makes this read-then-insert safe against a parallel drink.
    consumed = consumed_on(session, user_id, now)
    if consumed + amount_ml > MAX_DAILY_ML:
        raise WaterLimitReached
    session.add(
        WaterLog(user_id=user_id, season_id=season.id, occurred_at=now, amount_ml=amount_ml)
    )
    session.flush()
    return WaterDay(consumed_ml=consumed + amount_ml, goal_ml=cfg.water_goal_ml)


def undo_last(session: Session, user_id: int, now: dt.datetime) -> WaterDay:
    """Delete the caller's latest drink of the Rome day of `now`. Caller owns commit/rollback."""
    begin_write(session, user_id)
    try:
        season = current_season(session, now)
        cfg = load_season_config(season.year)
    except (SeasonNotFound, SeasonConfigNotFound):
        raise SeasonClosed from None

    last = session.scalar(
        select(WaterLog)
        .where(WaterLog.user_id == user_id, WaterLog.local_date == now.astimezone(ROME).date())
        .order_by(WaterLog.occurred_at.desc(), WaterLog.id.desc())
        .limit(1)
    )
    if last is None:
        raise NothingToUndo
    session.delete(last)
    session.flush()
    return WaterDay(consumed_ml=consumed_on(session, user_id, now), goal_ml=cfg.water_goal_ml)
