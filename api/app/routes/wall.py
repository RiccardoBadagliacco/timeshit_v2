from fastapi import APIRouter
from sqlalchemy import select

from app.auth.deps import AdminUser
from app.awards import awards_for, build_wall
from app.models import Season
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession, resolve_season_or_404, season_not_found
from app.schemas.wall import WallOut

router = APIRouter(tags=["wall"])


@router.get("/wall", response_model=WallOut)
def get_wall(user: AdminUser, session: DbSession, now: Now, season: SeasonParam = None) -> WallOut:
    row = resolve_season_or_404(session, season, now)
    awards = awards_for(row.year)
    if awards is None:
        raise season_not_found()
    years = [y for y in session.scalars(select(Season.year).order_by(Season.year)) if awards_for(y)]
    return build_wall(session, row, awards, years)
