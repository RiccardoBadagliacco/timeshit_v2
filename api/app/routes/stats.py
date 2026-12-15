from fastapi import APIRouter

from app.auth.deps import CurrentUser
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession, resolve_season_or_404
from app.schemas.stats import StatsOut
from app.services import stats as svc

router = APIRouter(tags=["stats"])


@router.get(
    "/stats",
    response_model=StatsOut,
    responses={404: {"description": "season_not_found: unknown season"}},
)
def get_stats(
    user: CurrentUser, session: DbSession, now: Now, season: SeasonParam = None
) -> StatsOut:
    row = resolve_season_or_404(session, season, now)
    return svc.stats(session, row, now)
