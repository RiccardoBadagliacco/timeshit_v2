from fastapi import APIRouter

from app.auth.deps import CurrentUser
from app.db_locks import try_lock_shared_for_app_write
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession, resolve_season_or_404
from app.schemas.challenge import ChallengeOut
from app.services import challenge as svc
from app.services.entries import WriteBusy, write_transaction

router = APIRouter(prefix="/challenge", tags=["challenge"])

SEASON_NOT_FOUND = {404: {"description": "season_not_found: unknown season or no config for it"}}


@router.get("", response_model=ChallengeOut | None, responses=SEASON_NOT_FOUND)
def get_challenge(
    user: CurrentUser, session: DbSession, now: Now, season: SeasonParam = None
) -> ChallengeOut | None:
    row = resolve_season_or_404(session, season, now)
    user_id = user.id
    # The first read of a week creates it and enrols the players, so this GET must commit. It
    # writes only while porting is not rewriting the season and nobody else is waiting on the
    # week: otherwise it shows what is stored instead of failing.
    try:
        with write_transaction(session):
            writable = svc.plays_now(row, now) and try_lock_shared_for_app_write(
                session, keep_timeout=True
            )
            return svc.current(session, user_id, row, now, writable=writable)
    except WriteBusy:
        return svc.current(session, user_id, row, now, writable=False)


@router.get("/weeks", response_model=list[ChallengeOut], responses=SEASON_NOT_FOUND)
def get_challenge_weeks(
    user: CurrentUser, session: DbSession, now: Now, season: SeasonParam = None
) -> list[ChallengeOut]:
    row = resolve_season_or_404(session, season, now)
    return svc.weeks(session, user.id, row, now)
