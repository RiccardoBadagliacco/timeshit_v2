from fastapi import APIRouter

from app.auth.deps import CurrentUser
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession, resolve_season_or_404
from app.schemas.challenge import ChallengeOut
from app.services import challenge as svc
from app.services.entries import write_transaction

router = APIRouter(prefix="/challenge", tags=["challenge"])

SEASON_NOT_FOUND = {404: {"description": "season_not_found: unknown season or no config for it"}}


@router.get("", response_model=ChallengeOut | None, responses=SEASON_NOT_FOUND)
def get_challenge(
    user: CurrentUser, session: DbSession, now: Now, season: SeasonParam = None
) -> ChallengeOut | None:
    row = resolve_season_or_404(session, season, now)
    user_id = user.id
    # The first read of a week creates it and enrols the players, so this GET must commit.
    with write_transaction(session):
        return svc.current(session, user_id, row, now)


@router.get("/weeks", response_model=list[ChallengeOut], responses=SEASON_NOT_FOUND)
def get_challenge_weeks(
    user: CurrentUser, session: DbSession, now: Now, season: SeasonParam = None
) -> list[ChallengeOut]:
    row = resolve_season_or_404(session, season, now)
    return svc.weeks(session, user.id, row, now)
