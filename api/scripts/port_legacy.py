"""Port the legacy DB into v3.

    uv run --env-file ../.env python -m scripts.port_legacy [--dry-run]

Reads SOURCE_DATABASE_URL (read-only transaction) and writes DATABASE_URL in one transaction.
After the commit it fills city and country of the entries that still lack them
(`scripts.backfill_places`, places only: stats and unlocks are not touched).
The target must already be at `alembic upgrade head`: migrations stay an explicit step, so the
script refuses to run instead of migrating on its own.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import make_engine
from app.porting import port_legacy
from app.porting.errors import describe_db_error
from app.settings import get_settings
from scripts.backfill_places import BackfillResult, backfill_places

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def _check_migrated(engine: Engine) -> str | None:
    heads = set(ScriptDirectory.from_config(Config(str(ALEMBIC_INI))).get_heads())
    with engine.connect() as conn:
        current = set(MigrationContext.configure(conn).get_current_heads())
    if current != heads:
        return f"target DB not at alembic head (current={sorted(current)}, head={sorted(heads)})"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Port legacy PoopLog data into v3.")
    parser.add_argument("--dry-run", action="store_true", help="run everything, then roll back")
    args = parser.parse_args(argv)

    settings = get_settings()
    if not settings.SOURCE_DATABASE_URL:
        print("SOURCE_DATABASE_URL is not set", file=sys.stderr)
        return 2
    source = make_engine(settings.SOURCE_DATABASE_URL)
    target = make_engine(settings.DATABASE_URL)
    places: BackfillResult | None = None
    places_error: str | None = None
    try:
        error = _check_migrated(target)
        if error:
            print(f"{error}: run `uv run alembic upgrade head` first", file=sys.stderr)
            return 2
        with Session(target) as session:
            report = port_legacy(source, session, now=dt.datetime.now(dt.UTC))
            if args.dry_run:
                session.rollback()
            else:
                session.commit()
        if not args.dry_run:
            try:
                places = backfill_places(target)
            except SQLAlchemyError as exc:
                places_error = describe_db_error(exc)
    except SQLAlchemyError as exc:
        # No traceback and no str(exc): driver messages quote the offending row values.
        print(f"database error, nothing committed: {describe_db_error(exc)}", file=sys.stderr)
        return 2
    finally:
        source.dispose()
        target.dispose()

    print("DRY RUN (rolled back)" if args.dry_run else "COMMITTED")
    print("\n".join(report.lines()))
    if places is not None:
        print(places.line(dry_run=False))
    if places_error is not None:
        print(f"porting committed, places backfill failed: {places_error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
