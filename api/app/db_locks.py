"""Advisory lock shared by the legacy porting and the app write path.

Porting rewrites entries, stats and engine unlocks of whole seasons, so it must not interleave with
a live write that recomputes the same rows. Every app write transaction takes the shared lock
(concurrent writers do not block each other); porting takes the exclusive one and so waits for
in-flight writes and holds off new ones until its transaction ends.
"""

from sqlalchemy import text
from sqlalchemy.orm import Session

# "POOPLOG" + 0x01, an arbitrary app-wide constant that fits a signed int64.
WRITE_LOCK_KEY = 0x504F4F504C4F4701


PORTING_LOCK_TIMEOUT = "30s"


def lock_exclusive_for_porting(session: Session) -> None:
    session.execute(text(f"SET LOCAL lock_timeout = '{PORTING_LOCK_TIMEOUT}'"))
    session.execute(
        text("SELECT pg_advisory_xact_lock(CAST(:key AS bigint))"), {"key": WRITE_LOCK_KEY}
    )


def lock_shared_for_app_write(session: Session) -> None:
    session.execute(
        text("SELECT pg_advisory_xact_lock_shared(CAST(:key AS bigint))"), {"key": WRITE_LOCK_KEY}
    )
