from fastapi import APIRouter

from app.auth.deps import CurrentUser
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession, load_config_or_404, resolve_season_or_404
from app.schemas.bulletin import BulletinOut
from app.services import bulletin as svc

router = APIRouter(tags=["bulletin"])


@router.get(
    "/bulletin",
    response_model=BulletinOut,
    responses={404: {"description": "season_not_found: unknown season or no config for it"}},
)
def get_bulletin(
    user: CurrentUser, session: DbSession, now: Now, season: SeasonParam = None
) -> BulletinOut:
    row = resolve_season_or_404(session, season, now)
    load_config_or_404(row.year)
    return svc.bulletin(session, user.id, row, now)
