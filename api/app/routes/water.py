import hashlib
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.auth.deps import CurrentUser, rate_limit_write
from app.routes.common import idempotency_store, write_busy
from app.routes.deps_time import Now
from app.routes.seasons import DbSession, load_config_or_404, resolve_season_or_404
from app.schemas.water import WaterAdd, WaterToday
from app.services import entries as entries_svc
from app.services import water as svc

router = APIRouter(prefix="/water", tags=["water"])

IDEMPOTENCY_STORE = "water_idempotency"


def _today(day: svc.WaterDay) -> WaterToday:
    return WaterToday(consumed_ml=day.consumed_ml, goal_ml=day.goal_ml, glasses=day.glasses)


@router.get("/today", response_model=WaterToday)
def water_today(user: CurrentUser, session: DbSession, now: Now) -> WaterToday:
    season = resolve_season_or_404(session, None, now)
    cfg = load_config_or_404(season.year)
    consumed = svc.consumed_on(session, user.id, now)
    return _today(svc.WaterDay(consumed_ml=consumed, goal_ml=cfg.water_goal_ml))


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=WaterToday,
    dependencies=[Depends(rate_limit_write)],
)
def add_water(
    request: Request,
    user: CurrentUser,
    session: DbSession,
    now: Now,
    body: WaterAdd | None = None,
    idempotency_key: Annotated[
        uuid.UUID | None,
        Header(
            alias="Idempotency-Key",
            description=(
                "Optional UUID against double taps: the same (user, key) gets the first response "
                "back for 10 minutes. Kept in process memory, so it only holds on a single worker."
            ),
        ),
    ] = None,
) -> WaterToday:
    user_id = user.id
    body = body or WaterAdd()

    def produce() -> WaterToday:
        try:
            with entries_svc.write_transaction(session):
                return _today(svc.add_water(session, user_id, body.amount_ml, now))
        except entries_svc.SeasonClosed:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="season_closed") from None
        except svc.WaterLimitReached:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, detail=svc.WaterLimitReached.code
            ) from None
        except entries_svc.WriteBusy:
            raise write_busy() from None

    if idempotency_key is None:
        return produce()
    fingerprint = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
    try:
        return idempotency_store(request, IDEMPOTENCY_STORE).run(
            user_id, str(idempotency_key), fingerprint, produce
        )
    except entries_svc.IdempotencyKeyReused:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="idempotency_key_reused"
        ) from None


@router.delete(
    "/last",
    response_model=WaterToday,
    dependencies=[Depends(rate_limit_write)],
    responses={
        404: {"description": "nothing_to_undo: no drink logged today"},
        409: {"description": "season_closed: no season is running"},
        503: {"description": "write_busy: retry after Retry-After"},
    },
)
def undo_water(user: CurrentUser, session: DbSession, now: Now) -> WaterToday:
    user_id = user.id
    try:
        with entries_svc.write_transaction(session):
            return _today(svc.undo_last(session, user_id, now))
    except entries_svc.SeasonClosed:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="season_closed") from None
    except svc.NothingToUndo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=svc.NothingToUndo.code) from None
    except entries_svc.WriteBusy:
        raise write_busy() from None
