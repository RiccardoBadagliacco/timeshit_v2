from datetime import datetime, time, timedelta

from fastapi import APIRouter, Request
from sqlalchemy import func, select

from app.auth.deps import CurrentUser, is_admin
from app.gamification import level_from_xp, rank_title
from app.models import PoopEntry, UserSeasonStats
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession, load_config_or_404, resolve_season_or_404
from app.schemas.me import MeOut, ProfileOut
from app.services.achievements import count_unlocked
from app.services.reminder_rules import ROME
from app.services.seasons import is_writable

router = APIRouter(tags=["me"])


# The day is matched as an occurred_at range so the partial index (season_id, user_id,
# occurred_at) serves the count.
def _rome_day_bounds(now: datetime) -> tuple[datetime, datetime]:
    today = now.astimezone(ROME).date()
    return (
        datetime.combine(today, time.min, tzinfo=ROME),
        datetime.combine(today + timedelta(days=1), time.min, tzinfo=ROME),
    )


@router.get("/me", response_model=MeOut)
def get_me(
    request: Request,
    user: CurrentUser,
    session: DbSession,
    now: Now,
    season: SeasonParam = None,
) -> MeOut:
    row = resolve_season_or_404(session, season, now)
    cfg = load_config_or_404(row.year)
    writable = is_writable(row, now)

    stats = session.execute(
        select(
            UserSeasonStats.xp,
            UserSeasonStats.total,
            UserSeasonStats.weight_g,
            UserSeasonStats.streak_cur,
            UserSeasonStats.streak_max,
            UserSeasonStats.last_at,
        ).where(UserSeasonStats.user_id == user.id, UserSeasonStats.season_id == row.id)
    ).one_or_none()

    today = 0
    if writable:
        day_start, day_end = _rome_day_bounds(now)
        today = session.scalar(
            select(func.count())
            .select_from(PoopEntry)
            .where(
                PoopEntry.season_id == row.id,
                PoopEntry.user_id == user.id,
                PoopEntry.deleted_at.is_(None),
                PoopEntry.occurred_at >= day_start,
                PoopEntry.occurred_at < day_end,
            )
        )

    xp = stats.xp if stats else 0
    level, xp_in_level, xp_for_next = level_from_xp(xp, cfg.level_curve)
    return MeOut(
        user=ProfileOut(
            username=user.username, first_name=user.first_name, photo_url=user.photo_url
        ),
        season=row.year,
        level=level,
        xp=xp,
        xp_in_level=xp_in_level,
        xp_for_next=xp_for_next,
        total=stats.total if stats else 0,
        today=today or 0,
        weight_g=stats.weight_g if stats else 0,
        streak_cur=stats.streak_cur if stats else 0,
        streak_max=stats.streak_max if stats else 0,
        last_at=stats.last_at if stats else None,
        is_writable=writable,
        rank_title=rank_title(level, cfg.level_curve),
        achievements_unlocked=count_unlocked(
            session, user.id, row.id, [a.code for a in cfg.achievements]
        ),
        achievements_total=len(cfg.achievements),
        is_admin=is_admin(request, user),
    )
