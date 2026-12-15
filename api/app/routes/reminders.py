from fastapi import APIRouter, Depends

from app.auth.deps import CurrentUser, rate_limit_write
from app.routes.common import write_busy
from app.routes.deps_time import Now
from app.routes.seasons import DbSession
from app.schemas.reminders import RemindersIn, RemindersOut
from app.services import entries as entries_svc
from app.services import reminders as svc

router = APIRouter(prefix="/reminders", tags=["reminders"])


@router.get("", response_model=RemindersOut)
def get_reminders(user: CurrentUser, session: DbSession, now: Now) -> RemindersOut:
    return svc.get_prefs(session, user.id, now)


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
    user_id = user.id
    try:
        with entries_svc.write_transaction(session):
            entries_svc.begin_write(session, user_id)
            return svc.set_prefs(session, user_id, body, now)
    except entries_svc.WriteBusy:
        raise write_busy() from None
