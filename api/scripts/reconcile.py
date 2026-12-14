"""Reconcile the legacy DB against v3 for one season.

    uv run --env-file ../.env python -m scripts.reconcile --year 2026 [--csv reports/r.csv]

Read-only on both databases. Exit code 1 if any blocking check is a MISMATCH, 2 on a database
error, 0 otherwise.
Output carries aggregates and numeric legacy user ids only.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy.exc import SQLAlchemyError

from app.db import make_engine
from app.porting.errors import describe_db_error
from app.porting.reconcile import Check, reconcile
from app.settings import get_settings

MAX_LISTED = 40


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, dt.datetime):
        return value.astimezone(dt.UTC).isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict | list | tuple):
        return json.dumps(value, sort_keys=True, default=_cell)
    return str(value)


def write_csv(path: Path, checks: list[Check]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            ["year", "scope", "legacy_id", "check", "severity", "status", "expected", "actual"]
            + ["detail"]
        )
        for c in checks:
            w.writerow(
                [
                    c.year,
                    c.scope,
                    _cell(c.legacy_id),
                    c.name,
                    c.severity,
                    c.status,
                    _cell(c.expected),
                    _cell(c.actual),
                    c.detail,
                ]
            )


def blocking_mismatches(checks: list[Check]) -> list[Check]:
    return [c for c in checks if c.severity == "blocking" and not c.ok]


def _one(checks: list[Check], name: str) -> Check | None:
    return next((c for c in checks if c.scope == "season" and c.name == name), None)


def summary_lines(checks: list[Check], year: int) -> list[str]:
    tally: Counter[tuple[str, str]] = Counter((c.severity, c.status) for c in checks)
    lines = [f"reconcile {year}: {len(checks)} checks"]
    for sev in ("blocking", "info"):
        lines.append(f"  {sev}: OK={tally[sev, 'OK']} MISMATCH={tally[sev, 'MISMATCH']}")

    lines.append("totals (legacy -> v3)")
    for name, label, div in (
        ("entries_total", "entries", 1),
        ("weight_g_total", "kg", 1000),
        ("xp_total", "xp", 1),
        ("active_users", "active users", 1),
    ):
        c = _one(checks, name)
        if c:
            e, a = (c.expected / div, c.actual / div) if div != 1 else (c.expected, c.actual)
            lines.append(f"  {label}: {e:g} -> {a:g} [{c.status}]")

    by_name: dict[tuple[str, str], list[int]] = {}
    for c in checks:
        n = by_name.setdefault((c.severity, c.name), [0, 0])
        n[0 if c.ok else 1] += 1
    lines.append("check                              severity  OK  MISMATCH")
    for (sev, name), (ok, bad) in sorted(by_name.items()):
        lines.append(f"  {name:<32} {sev:<9} {ok:>3} {bad:>8}")

    bad_blocking = blocking_mismatches(checks)
    if bad_blocking:
        lines.append(f"blocking MISMATCH (first {min(len(bad_blocking), MAX_LISTED)})")
        for c in bad_blocking[:MAX_LISTED]:
            who = f"user {c.legacy_id}" if c.scope == "user" else "season"
            extra = f" [{c.detail}]" if c.detail else ""
            lines.append(
                f"  {c.name} {who}: legacy={_cell(c.expected)} v3={_cell(c.actual)}{extra}"
            )

    peak = _one(checks, "peak_hour_rome")
    if peak:
        lines.append(f"hour peak: {peak.detail} [{peak.status}, expected Rome {peak.expected}]")
    for name in ("engine_only_unlocks", "legacy_unlocks_not_in_catalog"):
        c = _one(checks, name)
        if c:
            lines.append(f"{name}: {c.actual} {c.detail}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reconcile legacy PoopLog data against v3.")
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--csv", type=Path, help="write every check to this CSV file")
    args = parser.parse_args(argv)

    settings = get_settings()
    if not settings.SOURCE_DATABASE_URL:
        print("SOURCE_DATABASE_URL is not set", file=sys.stderr)
        return 2
    source = make_engine(settings.SOURCE_DATABASE_URL)
    target = make_engine(settings.DATABASE_URL)
    try:
        checks = reconcile(source, target, args.year)
    except SQLAlchemyError as exc:
        # No traceback and no str(exc): driver messages quote the offending row values.
        print(f"database error: {describe_db_error(exc)}", file=sys.stderr)
        return 2
    finally:
        source.dispose()
        target.dispose()

    if args.csv:
        write_csv(args.csv, checks)
    print("\n".join(summary_lines(checks, args.year)))
    if args.csv:
        print(f"csv: {args.csv}")
    return 1 if blocking_mismatches(checks) else 0


if __name__ == "__main__":
    raise SystemExit(main())
