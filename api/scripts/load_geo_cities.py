"""Load `api/data/geo/cities1000.tsv.gz` into `geo_city`.

    uv run --env-file ../.env python -m scripts.load_geo_cities [--file PATH] [--dry-run]

Idempotent: the file is COPYed into a temporary table, then upserted. Rows already equal to the file
are not rewritten, so the second run changes nothing. Ids that are no longer in the file (a place
the dataset stopped listing, e.g. a neighbourhood now filtered out) are pruned: first the
`city_id`, `country_code` and `geo_resolved_at` of the entries pointing at them are cleared, so
`scripts.backfill_places` re-resolves those entries, then the rows are deleted. Never TRUNCATE
`geo_city`, and never delete before the entries are cleared: `poop_entry.city_id` is ON DELETE SET
NULL, which would drop the city but leave a stale country and resolution time behind. All of it is
one transaction under the shared write lock (`app.db_locks`). The migrations never load data; run
this after `alembic upgrade head`, then `scripts.backfill_places` for the entries logged meanwhile.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import make_engine
from app.db_locks import lock_shared_for_app_write
from app.porting.errors import describe_db_error
from app.settings import get_settings

DEFAULT_FILE = Path(__file__).resolve().parents[1] / "data" / "geo" / "cities1000.tsv.gz"
COLUMNS = ("geoname_id", "name", "name_it", "country_code", "lat", "lng", "population")
STAGE = "geo_city_stage"

UPSERT = f"""
WITH up AS (
    INSERT INTO geo_city AS g ({", ".join(COLUMNS)})
    SELECT {", ".join(COLUMNS)} FROM {STAGE}
    ON CONFLICT (geoname_id) DO UPDATE SET
        name = EXCLUDED.name,
        name_it = EXCLUDED.name_it,
        country_code = EXCLUDED.country_code,
        lat = EXCLUDED.lat,
        lng = EXCLUDED.lng,
        population = EXCLUDED.population
    WHERE (g.name, g.name_it, g.country_code, g.lat, g.lng, g.population)
        IS DISTINCT FROM
        (EXCLUDED.name, EXCLUDED.name_it, EXCLUDED.country_code, EXCLUDED.lat, EXCLUDED.lng,
         EXCLUDED.population)
    RETURNING (xmax = 0) AS inserted
)
SELECT count(*) FILTER (WHERE inserted), count(*) FILTER (WHERE NOT inserted) FROM up
"""

# city_id references geo_city, so "not in the stage" is the same set as "pruned below".
RESET_ENTRIES = f"""
UPDATE poop_entry e SET city_id = NULL, country_code = NULL, geo_resolved_at = NULL
WHERE e.city_id IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM {STAGE} s WHERE s.geoname_id = e.city_id)
"""
PRUNE = f"""
DELETE FROM geo_city g
WHERE NOT EXISTS (SELECT 1 FROM {STAGE} s WHERE s.geoname_id = g.geoname_id)
"""


@dataclass(frozen=True, slots=True)
class LoadResult:
    rows: int
    inserted: int
    updated: int
    pruned: int = 0
    entries_reset: int = 0

    @property
    def unchanged(self) -> int:
        return self.rows - self.inserted - self.updated


def read_rows(path: Path) -> Iterator[tuple[int, str, str | None, str, float, float, int]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)
        header = tuple(next(reader, ()))
        if header != COLUMNS:
            raise ValueError(f"unexpected header in {path.name}: {header}")
        for line, f in enumerate(reader, start=2):
            if len(f) != len(COLUMNS):
                raise ValueError(f"{path.name}:{line}: expected {len(COLUMNS)} columns")
            yield int(f[0]), f[1], f[2] or None, f[3], float(f[4]), float(f[5]), int(f[6])


def load_geo_cities(session: Session, path: Path = DEFAULT_FILE) -> LoadResult:
    """Upsert `path` into `geo_city` and prune what it no longer lists, in the caller's transaction.

    The caller commits. An empty file is refused: it would prune the whole table.
    """
    lock_shared_for_app_write(session)
    total = 0
    with session.connection().connection.driver_connection.cursor() as cursor:
        cursor.execute(f"DROP TABLE IF EXISTS pg_temp.{STAGE}")
        cursor.execute(
            f"CREATE TEMP TABLE {STAGE} (LIKE geo_city INCLUDING DEFAULTS) ON COMMIT DROP"
        )
        with cursor.copy(f"COPY {STAGE} ({', '.join(COLUMNS)}) FROM STDIN") as copy:
            for row in read_rows(path):
                copy.write_row(row)
                total += 1
        # Without a key and stats on the stage, the planner can pick a nested-loop anti-join
        # for PRUNE: 160k x 160k rows, which never finishes.
        cursor.execute(f"ALTER TABLE {STAGE} ADD PRIMARY KEY (geoname_id)")
        cursor.execute(f"ANALYZE {STAGE}")
    if total == 0:
        raise ValueError(f"{path.name} has no rows, refusing to prune the whole table")
    inserted, updated = session.execute(text(UPSERT)).one()
    # A first load fills geo_city inside this transaction: without fresh stats the planner
    # takes it for empty and the prune below turns quadratic (it hung CI for 20 minutes).
    session.execute(text("ANALYZE geo_city"))
    entries_reset = session.execute(text(RESET_ENTRIES)).rowcount
    pruned = session.execute(text(PRUNE)).rowcount
    session.execute(text(f"DROP TABLE {STAGE}"))
    return LoadResult(total, inserted, updated, pruned, entries_reset)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Load the GeoNames city list into geo_city.")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--dry-run", action="store_true", help="run everything, then roll back")
    args = parser.parse_args(argv)

    engine = make_engine(get_settings().DATABASE_URL)
    try:
        with Session(engine) as session:
            result = load_geo_cities(session, args.file)
            if args.dry_run:
                session.rollback()
            else:
                session.commit()
    except (OSError, ValueError) as exc:
        print(f"cannot read {args.file.name}: {exc}", file=sys.stderr)
        return 2
    except SQLAlchemyError as exc:
        print(f"database error, nothing committed: {describe_db_error(exc)}", file=sys.stderr)
        return 2
    finally:
        engine.dispose()
    print("DRY RUN (rolled back)" if args.dry_run else "COMMITTED")
    print(
        f"geo_city: {result.rows} rows in file, {result.inserted} inserted, "
        f"{result.updated} updated, {result.unchanged} unchanged, {result.pruned} pruned, "
        f"{result.entries_reset} entries reset"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
