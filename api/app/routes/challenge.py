from fastapi import APIRouter, HTTPException, status

from app.auth.deps import CurrentUser
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession
from app.schemas.challenge import ChallengeOut

router = APIRouter(prefix="/challenge", tags=["challenge"])

SEASON_NOT_FOUND = {404: {"description": "season_not_found: unknown season or no config for it"}}


@router.get("", response_model=ChallengeOut | None, responses=SEASON_NOT_FOUND)
def get_challenge(
    user: CurrentUser, session: DbSession, now: Now, season: SeasonParam = None
) -> ChallengeOut | None:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, detail="not_implemented")


@router.get("/weeks", response_model=list[ChallengeOut], responses=SEASON_NOT_FOUND)
def get_challenge_weeks(
    user: CurrentUser, session: DbSession, now: Now, season: SeasonParam = None
) -> list[ChallengeOut]:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, detail="not_implemented")
