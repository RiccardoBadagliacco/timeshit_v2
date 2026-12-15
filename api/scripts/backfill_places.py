"""Fill the place of entries logged before `geo_city` was loaded (or ported from the legacy bot).

    uv run --env-file ../.env python -m scripts.backfill_places [--dry-run] [--reresolve]
        [--batch-size N]

Touches `poop_entry.city_id`, `country_code` and `geo_resolved_at` and nothing else: no stats, XP
or unlocks are recomputed, so a frozen season (2026) keeps its figures. It covers every season,
live or deleted entries alike (a deleted entry can be restored by the porting).

Entries with coordinates and `geo_resolved_at IS NULL` are read in id order, `--batch-size` (500) at
a time, each batch in its own transaction under the shared write lock (`app.db_locks`): app writes
keep going, a running porting makes it wait. Entries with no city within 30 km stay unresolved, so
each run looks at them again; the keyset on id means they cannot loop. Idempotent. Output has
counts only, never coordinates.

`--reresolve` reads every entry with coordinates, resolved or not, and writes the place the current
lookup gives (or clears it when no city is within 30 km): run it after the lookup rules change.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from dataclasses import dataclass

from sqlalchemy import Engine, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.clock import get_now
from app.db import make_engine
from app.db_locks import lock_shared_for_app_write
from app.models import GeoCity, PoopEntry
from app.porting.errors import describe_db_error
from app.services.places import nearest_place
from app.settings import get_settings

BATCH_SIZE = 500

SET_PLACE = text(
    "UPDATE poop_entry SET city_id = :city_id, country_code = :country_code,"
    " geo_resolved_at = :resolved_at WHERE id = :id AND geo_resolved_at IS NULL"
)
RESET_PLACE = text(
    "UPDATE poop_entry SET city_id = :city_id, country_code = :country_code,"
    " geo_resolved_at = :resolved_at WHERE id = :id"
)


@dataclass(slots=True)
class BackfillResult:
    scanned: int = 0
    resolved: int = 0
    batches: int = 0
    geo_city_empty: bool = False

    @property
    def unmatched(self) -> int:
        return self.scanned - self.resolved

    def line(self, *, dry_run: bool) -> str:
        if self.geo_city_empty:
            return "places: geo_city is empty, nothing to do (run scripts.load_geo_cities first)"
        verb = "would resolve" if dry_run else "resolved"
        return (
            f"places: {self.scanned} entries with a position and no place, {verb} {self.resolved}, "
            f"{self.unmatched} with no city within 30 km ({self.batches} batches)"
        )


def backfill_places(
    engine: Engine,
    *,
    batch_size: int = BATCH_SIZE,
    dry_run: bool = False,
    reresolve: bool = False,
    now: dt.datetime | None = None,
) -> BackfillResult:
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    result = BackfillResult()
    resolved_at = now or get_now()
    last_id = 0
    while True:
        with Session(engine) as session:
            lock_shared_for_app_write(session)
            if result.batches == 0 and session.scalar(select(GeoCity.geoname_id).limit(1)) is None:
                result.geo_city_empty = True
                return result
            filters = [
                PoopEntry.id > last_id,
                PoopEntry.lat.is_not(None),
                PoopEntry.lng.is_not(None),
            ]
            if not reresolve:
                filters.append(PoopEntry.geo_resolved_at.is_(None))
            rows = session.execute(
                select(PoopEntry.id, PoopEntry.lat, PoopEntry.lng)
                .where(*filters)
                .order_by(PoopEntry.id)
                .limit(batch_size)
            ).all()
            if not rows:
                return result
            found = []
            cleared = []
            for row in rows:
                place = nearest_place(session, row.lat, row.lng)
                if place is not None:
                    found.append(
                        {
                            "id": row.id,
                            "city_id": place.city_id,
                            "country_code": place.country_code,
                            "resolved_at": resolved_at,
                        }
                    )
                elif reresolve:
                    cleared.append(
                        {"id": row.id, "city_id": None, "country_code": None, "resolved_at": None}
                    )
            if not dry_run:
                writes = found + cleared
                if writes:
                    session.execute(RESET_PLACE if reresolve else SET_PLACE, writes)
            if dry_run:
                session.rollback()
            else:
                session.commit()
        result.batches += 1
        result.scanned += len(rows)
        result.resolved += len(found)
        last_id = rows[-1].id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Backfill city and country of existing entries.")
    parser.add_argument(
        "--dry-run", action="store_true", help="count what would change, write nothing"
    )
    parser.add_argument(
        "--reresolve",
        action="store_true",
        help="recompute the place of every entry with coordinates, resolved ones included",
    )
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    args = parser.parse_args(argv)

    engine = make_engine(get_settings().DATABASE_URL)
    try:
        result = backfill_places(
            engine, batch_size=args.batch_size, dry_run=args.dry_run, reresolve=args.reresolve
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except SQLAlchemyError as exc:
        print(f"database error: {describe_db_error(exc)}", file=sys.stderr)
        return 2
    finally:
        engine.dispose()
    print(result.line(dry_run=args.dry_run))
    return 2 if result.geo_city_empty else 0


if __name__ == "__main__":
    raise SystemExit(main())
