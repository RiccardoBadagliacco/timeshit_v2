import threading

from fastapi import HTTPException, Request, status

from app.gamification.trophies import Progress
from app.schemas.achievements import CounterOut, TargetOut
from app.services import achievements as achievements_svc
from app.services import entries as entries_svc

_store_guard = threading.Lock()


def idempotency_store(
    request: Request, name: str = "entries_idempotency"
) -> entries_svc.IdempotencyStore:
    state = request.app.state
    with _store_guard:
        if not hasattr(state, name):
            setattr(state, name, entries_svc.IdempotencyStore())
        store: entries_svc.IdempotencyStore = getattr(state, name)
    return store


def write_busy() -> HTTPException:
    return HTTPException(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="write_busy",
        headers={"Retry-After": str(entries_svc.WRITE_RETRY_AFTER_S)},
    )


def counter_out(p: Progress) -> CounterOut:
    return CounterOut(current=p.current, target=p.target, label=p.label)


def target_out(t: achievements_svc.TargetInfo) -> TargetOut:
    return TargetOut(
        code=t.code,
        title=t.title,
        emoji=t.emoji,
        description=t.description,
        category=t.category,
        progress=counter_out(t.progress),
    )
