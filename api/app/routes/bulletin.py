from fastapi import APIRouter, HTTPException, status

from app.auth.deps import CurrentUser
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession
from app.schemas.bulletin import BulletinOut

router = APIRouter(tags=["bulletin"])


@router.get(
    "/bulletin",
    response_model=BulletinOut,
    responses={404: {"description": "season_not_found: unknown season or no config for it"}},
)
def get_bulletin(
    user: CurrentUser, session: DbSession, now: Now, season: SeasonParam = None
) -> BulletinOut:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, detail="not_implemented")
