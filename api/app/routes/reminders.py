from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.deps import CurrentUser, rate_limit_write
from app.routes.deps_time import Now
from app.routes.seasons import DbSession
from app.schemas.reminders import RemindersIn, RemindersOut

router = APIRouter(prefix="/reminders", tags=["reminders"])


@router.get("", response_model=RemindersOut)
def get_reminders(user: CurrentUser, session: DbSession, now: Now) -> RemindersOut:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, detail="not_implemented")


@router.put(
    "",
    response_model=RemindersOut,
    dependencies=[Depends(rate_limit_write)],
    responses={
        429: {"description": "Too many writes: wait for Retry-After"},
        503: {"description": "write_busy: retry after Retry-After"},
    },
)
def put_reminders(
    body: RemindersIn, user: CurrentUser, session: DbSession, now: Now
) -> RemindersOut:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, detail="not_implemented")
