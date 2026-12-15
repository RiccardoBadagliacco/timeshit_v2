"""Advisory lock shared by the legacy porting and the app write path.

Porting rewrites entries, stats and engine unlocks of whole seasons, so it must not interleave with
a live write that recomputes the same rows. Every app write transaction takes the shared lock
(concurrent writers do not block each other); porting takes the exclusive one and so waits for
in-flight writes and holds off new ones until its transaction ends.
"""

from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

# "POOPLOG" + 0x01, an arbitrary app-wide constant that fits a signed int64.
WRITE_LOCK_KEY = 0x504F4F504C4F4701


PORTING_LOCK_TIMEOUT = "30s"
# How long best-effort writers (scheduler jobs, opportunistic writes on a GET) wait for the shared
# lock before they give up and leave the work to the next run.
BEST_EFFORT_LOCK_TIMEOUT = "1s"
LOCK_NOT_AVAILABLE_SQLSTATE = "55P03"


def is_lock_timeout(exc: OperationalError) -> bool:
    orig = exc.orig
    sqlstate = getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)
    return sqlstate == LOCK_NOT_AVAILABLE_SQLSTATE


def lock_exclusive_for_porting(session: Session) -> None:
    session.execute(text(f"SET LOCAL lock_timeout = '{PORTING_LOCK_TIMEOUT}'"))
    session.execute(
        text("SELECT pg_advisory_xact_lock(CAST(:key AS bigint))"), {"key": WRITE_LOCK_KEY}
    )


def lock_shared_for_app_write(session: Session) -> None:
    session.execute(
        text("SELECT pg_advisory_xact_lock_shared(CAST(:key AS bigint))"), {"key": WRITE_LOCK_KEY}
    )


def try_lock_shared_for_app_write(
    session: Session, timeout: str | None = None, *, keep_timeout: bool = False
) -> bool:
    """The shared lock, or False if porting holds the exclusive one for longer than `timeout`.

    The wait runs in a savepoint so that giving up leaves the transaction usable. The timeout is
    dropped again once the lock is held unless `keep_timeout`, for callers whose later statements
    must not wait long either.
    """
    try:
        with session.begin_nested():
            session.execute(
                text(f"SET LOCAL lock_timeout = '{timeout or BEST_EFFORT_LOCK_TIMEOUT}'")
            )
            lock_shared_for_app_write(session)
    except OperationalError as exc:
        if not is_lock_timeout(exc):
            raise
        return False
    if not keep_timeout:
        session.execute(text("SET LOCAL lock_timeout = DEFAULT"))
    return True
