import datetime as dt
import hashlib
import threading
import uuid
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Path,
    Query,
    Request,
    Response,
    status,
)
from sqlalchemy.orm import Session

from app.auth.deps import CurrentUser, rate_limit_write
from app.clock import get_now
from app.db import get_session
from app.gamification import level_from_xp, load_season_config, rank_title
from app.models import PoopEntry, Season
from app.routes.achievements import target_out
from app.routes.params import SeasonParam
from app.schemas.entries import (
    DayCount,
    EntryCreate,
    EntryCreated,
    EntryDays,
    EntryList,
    EntryOut,
    MonthKpi,
    ProgressOut,
    UnlockOut,
)
from app.services import entries as svc
from app.services.seasons import SeasonNotFound, current_season, resolve_season

router = APIRouter(prefix="/entries", tags=["entries"])

SessionDep = Annotated[Session, Depends(get_session)]
NowDep = Annotated[dt.datetime, Depends(get_now)]
EntryId = Annotated[int, Path(ge=1, le=2**63 - 1)]
MonthQuery = Annotated[int | None, Query(ge=1, le=12)]

_store_guard = threading.Lock()


def idempotency_store(
    request: Request, name: str = "entries_idempotency"
) -> svc.IdempotencyStore:
    state = request.app.state
    with _store_guard:
        if not hasattr(state, name):
            setattr(state, name, svc.IdempotencyStore())
        store: svc.IdempotencyStore = getattr(state, name)
    return store


def _entry_out(entry: PoopEntry, season_year: int) -> EntryOut:
    return EntryOut(
        id=entry.id,
        season=season_year,
        occurred_at=entry.occurred_at,
        local_date=entry.local_date,
        consistency=entry.consistency,
        size=entry.size,
        shape=entry.shape,
        location=entry.location,
        note=entry.note,
        note_private=entry.note_private,
        tags=list(entry.tags),
        duration_s=entry.duration_s,
        lat=entry.lat,
        lng=entry.lng,
        accuracy=entry.accuracy,
        xp=entry.xp_awarded,
        weight_g=entry.weight_g,
    )


def _created(result: svc.CreatedEntry) -> EntryCreated:
    stats = result.stats
    curve = load_season_config(result.season.year).level_curve
    # Stats cover every entry including the new one, so the level before is what the rest earned.
    previous_level, _, _ = level_from_xp(stats.xp - result.entry.xp_awarded, curve)
    return EntryCreated(
        entry=_entry_out(result.entry, result.season.year),
        xp=result.entry.xp_awarded,
        new_unlocks=[
            UnlockOut(code=u.code, title=u.title, emoji=u.emoji) for u in result.new_unlocks
        ],
        progress=ProgressOut(
            level=stats.level,
            xp_in_level=stats.xp_in_level,
            xp_for_next=stats.xp_for_next,
            season_xp=stats.xp,
            total=stats.total,
            streak_cur=stats.streak_cur,
        ),
        level_up=stats.level > previous_level,
        previous_level=previous_level,
        rank_title=rank_title(stats.level, curve),
        targets=[target_out(t) for t in result.targets],
    )


def write_busy() -> HTTPException:
    return HTTPException(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="write_busy",
        headers={"Retry-After": str(svc.WRITE_RETRY_AFTER_S)},
    )


def _invalid_codes(exc: svc.InvalidCodes) -> HTTPException:
    detail = [
        {"loc": ["body", field], "msg": "invalid value for this season", "type": kind}
        for field, kind in sorted(exc.fields.items())
    ]
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=detail)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=EntryCreated,
    dependencies=[Depends(rate_limit_write)],
)
def create_entry(
    body: EntryCreate,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    now: NowDep,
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
) -> EntryCreated:
    user_id = user.id

    def produce() -> EntryCreated:
        try:
            with svc.write_transaction(session):
                return _created(svc.create_entry(session, user_id, body, now))
        except svc.SeasonClosed:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="season_closed") from None
        except svc.InvalidCodes as exc:
            raise _invalid_codes(exc) from None
        except svc.WriteBusy:
            raise write_busy() from None

    if idempotency_key is None:
        return produce()
    fingerprint = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
    try:
        return idempotency_store(request).run(user_id, str(idempotency_key), fingerprint, produce)
    except svc.IdempotencyKeyReused:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="idempotency_key_reused"
        ) from None


@router.delete(
    "/{entry_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    dependencies=[Depends(rate_limit_write)],
)
def delete_entry(
    entry_id: EntryId, user: CurrentUser, session: SessionDep, now: NowDep
) -> Response:
    user_id = user.id
    try:
        with svc.write_transaction(session):
            svc.delete_entry(session, user_id, entry_id, now)
    except svc.EntryNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="entry_not_found") from None
    except svc.SeasonArchived:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="season_archived") from None
    except svc.WriteBusy:
        raise write_busy() from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _read_scope(
    session: Session, year: int | None, month: int | None, now: dt.datetime
) -> tuple[Season, int]:
    try:
        season = resolve_season(session, year, now)
    except SeasonNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="season_not_found") from None
    return season, month if month is not None else svc.default_month(now)


@router.get("/last", response_model=EntryOut)
def last_entry(user: CurrentUser, session: SessionDep, now: NowDep) -> EntryOut:
    try:
        season = current_season(session, now)
    except SeasonNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="season_not_found") from None
    entry = svc.last_entry(session, user.id, season)
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="no_entries")
    return _entry_out(entry, season.year)


@router.get("/days", response_model=EntryDays)
def entry_days(
    user: CurrentUser,
    session: SessionDep,
    now: NowDep,
    season: SeasonParam = None,
    month: MonthQuery = None,
) -> EntryDays:
    resolved, month = _read_scope(session, season, month, now)
    counts = svc.month_days(session, user.id, resolved, month)
    return EntryDays(
        season=resolved.year,
        month=month,
        days=[DayCount(date=day, count=n) for day, n in counts],
        kpi=MonthKpi(
            total=sum(n for _, n in counts),
            active_days=len(counts),
            max_in_day=max((n for _, n in counts), default=0),
        ),
    )


@router.get("", response_model=EntryList)
def list_entries(
    user: CurrentUser,
    session: SessionDep,
    now: NowDep,
    season: SeasonParam = None,
    month: MonthQuery = None,
) -> EntryList:
    resolved, month = _read_scope(session, season, month, now)
    rows = svc.list_month(session, user.id, resolved, month)
    return EntryList(
        season=resolved.year,
        month=month,
        entries=[_entry_out(e, resolved.year) for e in rows],
    )
