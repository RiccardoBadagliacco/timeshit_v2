"""Legacy vs v3 reconciliation for one season.

Read-only on both databases. The expectations are restated here in SQL on purpose, without
importing the porting or the engine: a bug shared with them must not cancel out. Output holds
aggregates and numeric ids only (never names, notes, coordinates or telegram ids).
"""

from __future__ import annotations

import datetime as dt
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal
from zoneinfo import ZoneInfo

from sqlalchemy import Connection, Engine, text

ROME = ZoneInfo("Europe/Rome")
PEAK_ROME_HOURS = range(7, 10)

Severity = Literal["blocking", "info"]
Scope = Literal["season", "user"]

CONSISTENCY = {
    "hard": "dura",
    "normal": "normale",
    "soft": "normale",
    "morbida": "morbida",
    "liq": "liquida",
    "pellets": "dura",
}
SHAPE = {"pellets": "palline"}
SIZE = {"S": "piccola", "M": "media", "L": "grande", "XL": "boss"}
LOCATION = {
    "home": "casa",
    "work": "lavoro",
    "wild": "natura",
    "public": "pubblico",
    "travel": "viaggio",
    "friend": "ospite",
}
# stats_service.get_bucket_stats_by_year: grams per legacy size, unknown sizes count as "M".
LEGACY_GRAMS = {"S": 120, "M": 180, "L": 250, "XL": 350}
LEGACY_GRAMS_DEFAULT = 180
LEGACY_HOME = "home"


def _ts(column: str) -> str:
    return f"({column} AT TIME ZONE 'UTC')"


_TS = _ts("created_at")


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    severity: Severity
    scope: Scope
    year: int
    legacy_id: int | None
    expected: Any
    actual: Any
    ok: bool
    detail: str = ""

    @property
    def status(self) -> str:
        return "OK" if self.ok else "MISMATCH"


@dataclass(slots=True)
class _Agg:
    n: int = 0
    xp: int = 0
    grams: int = 0
    min_at: dt.datetime | None = None
    max_at: dt.datetime | None = None
    epoch_sum: Decimal = Decimal(0)
    coords: int = 0


@dataclass(slots=True)
class _Side:
    per_user: dict[int | None, _Agg]
    dims: dict[str, dict[int | None, dict[str, int]]]
    ids: set[int]
    hist_utc: list[int]
    hist_rome: list[int]
    unlocks: dict[int | None, dict[str, dt.datetime]]


def _lit(value: str | int) -> str:
    return str(value) if isinstance(value, int) else "'" + value.replace("'", "''") + "'"


def _case(column: str, mapping: dict[str, Any], otherwise: str) -> str:
    whens = " ".join(f"WHEN {_lit(k)} THEN {_lit(v)}" for k, v in mapping.items())
    return f"CASE {column} {whens} ELSE {otherwise} END"


_LEGACY_DIMS = {
    "consistency": _case(
        "consistency", CONSISTENCY, "'unmapped:' || coalesce(consistency, 'null')"
    ),
    "shape": _case("consistency", SHAPE, "'none'"),
    "size": _case("size", SIZE, "'unmapped:' || coalesce(size, 'null')"),
    "location": _case("location", LOCATION, "'unmapped:' || coalesce(location, 'null')"),
}
_V3_DIMS = {
    "consistency": "consistency",
    "shape": "coalesce(shape, 'none')",
    "size": "size",
    "location": "location",
}
_LEGACY_GRAMS_SQL = _case("size", LEGACY_GRAMS, str(LEGACY_GRAMS_DEFAULT))


def _hist(rows: Any) -> list[int]:
    out = [0] * 24
    for hour, n in rows:
        out[int(hour)] = int(n)
    return out


def _begin_readonly(conn: Connection) -> None:
    conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))


def _read_legacy(conn: Connection, start: dt.datetime, end: dt.datetime) -> _Side:
    win = {"start": start, "end": end}
    where = f"WHERE {_TS} >= :start AND {_TS} < :end"

    per_user: dict[int | None, _Agg] = {}
    q = text(
        f"""
        SELECT user_id, count(*), coalesce(sum(xp_awarded), 0), sum({_LEGACY_GRAMS_SQL}),
               min({_TS}), max({_TS}), sum(extract(epoch FROM {_TS})::numeric),
               count(*) FILTER (WHERE lat IS NOT NULL AND lng IS NOT NULL
                                AND location <> '{LEGACY_HOME}')
        FROM poopentry {where} GROUP BY user_id
        """
    )
    for uid, n, xp, grams, lo, hi, epoch, coords in conn.execute(q, win):
        per_user[uid] = _Agg(n, xp, grams, lo, hi, Decimal(epoch), coords)

    dims: dict[str, dict[int | None, dict[str, int]]] = {}
    for name, expr in _LEGACY_DIMS.items():
        by_user: dict[int | None, dict[str, int]] = {}
        sql = f"SELECT user_id, {expr}, count(*) FROM poopentry {where} GROUP BY 1, 2"
        for uid, key, n in conn.execute(text(sql), win):
            by_user.setdefault(uid, {})[key] = n
        dims[name] = by_user

    ids = {r[0] for r in conn.execute(text(f"SELECT id FROM poopentry {where}"), win)}
    hist_utc = _hist(
        conn.execute(
            text(
                f"SELECT extract(hour FROM created_at), count(*) FROM poopentry {where} GROUP BY 1"
            ),
            win,
        )
    )
    hist_rome = _hist(
        conn.execute(
            text(
                f"SELECT extract(hour FROM {_TS} AT TIME ZONE 'Europe/Rome'), count(*)"
                f" FROM poopentry {where} GROUP BY 1"
            ),
            win,
        )
    )

    unlocks: dict[int | None, dict[str, dt.datetime]] = {}
    ua = text(
        f"""
        SELECT user_id, achievement_id, min({_ts("unlocked_at")}) FROM userachievement
        WHERE {_ts("unlocked_at")} >= :start AND {_ts("unlocked_at")} < :end
        GROUP BY user_id, achievement_id
        """
    )
    for uid, code, at in conn.execute(ua, win):
        unlocks.setdefault(uid, {})[code] = at
    return _Side(per_user, dims, ids, hist_utc, hist_rome, unlocks)


def _read_v3(conn: Connection, year: int, season_id: int) -> tuple[_Side, dict[int, int | None]]:
    users = {r[0]: r[1] for r in conn.execute(text("SELECT id, legacy_id FROM app_user"))}
    base = "e.season_id = :sid AND e.deleted_at IS NULL AND e.legacy_id IS NOT NULL"
    p = {"sid": season_id}

    def key(uid: int) -> int | None:
        return users.get(uid)

    per_user: dict[int | None, _Agg] = {}
    q = text(
        f"""
        SELECT e.user_id, count(*), coalesce(sum(e.xp_awarded), 0), coalesce(sum(e.weight_g), 0),
               min(e.occurred_at), max(e.occurred_at),
               sum(extract(epoch FROM e.occurred_at)::numeric),
               count(*) FILTER (WHERE e.lat IS NOT NULL AND e.lng IS NOT NULL)
        FROM poop_entry e WHERE {base} GROUP BY e.user_id
        """
    )
    for uid, n, xp, grams, lo, hi, epoch, coords in conn.execute(q, p):
        per_user[key(uid)] = _Agg(n, xp, grams, lo, hi, Decimal(epoch), coords)

    dims: dict[str, dict[int | None, dict[str, int]]] = {}
    for name, expr in _V3_DIMS.items():
        by_user: dict[int | None, dict[str, int]] = {}
        sql = f"SELECT e.user_id, {expr}, count(*) FROM poop_entry e WHERE {base} GROUP BY 1, 2"
        for uid, k, n in conn.execute(text(sql), p):
            by_user.setdefault(key(uid), {})[k] = n
        dims[name] = by_user

    ids = {
        r[0] for r in conn.execute(text(f"SELECT e.legacy_id FROM poop_entry e WHERE {base}"), p)
    }
    hist_utc = _hist(
        conn.execute(
            text(
                "SELECT extract(hour FROM e.occurred_at AT TIME ZONE 'UTC'), count(*)"
                f" FROM poop_entry e WHERE {base} GROUP BY 1"
            ),
            p,
        )
    )
    hist_rome = _hist(
        conn.execute(
            text(
                "SELECT extract(hour FROM e.occurred_at AT TIME ZONE 'Europe/Rome'), count(*)"
                f" FROM poop_entry e WHERE {base} GROUP BY 1"
            ),
            p,
        )
    )

    unlocks: dict[int | None, dict[str, dt.datetime]] = {}
    ua = text(
        "SELECT user_id, code, unlocked_at FROM user_achievement"
        " WHERE season_id = :sid AND source = 'legacy'"
    )
    for uid, code, at in conn.execute(ua, p):
        unlocks.setdefault(key(uid), {})[code] = at
    return _Side(per_user, dims, ids, hist_utc, hist_rome, unlocks), users


def _fmt_counts(counts: Counter[str]) -> str:
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return ", ".join(f"{k}={v}" for k, v in ranked)


def _peak(hist: list[int]) -> int:
    return max(range(24), key=lambda h: (hist[h], -h))


class _Out:
    def __init__(self, year: int) -> None:
        self.year = year
        self.checks: list[Check] = []

    def add(
        self,
        name: str,
        severity: Severity,
        expected: Any,
        actual: Any,
        *,
        legacy_id: int | None = None,
        scope: Scope = "season",
        ok: bool | None = None,
        detail: str = "",
    ) -> None:
        self.checks.append(
            Check(
                name,
                severity,
                scope,
                self.year,
                legacy_id,
                expected,
                actual,
                expected == actual if ok is None else ok,
                detail,
            )
        )

    def user(
        self,
        name: str,
        severity: Severity,
        legacy_id: int | None,
        expected: Any,
        actual: Any,
        *,
        ok: bool | None = None,
        detail: str = "",
    ) -> None:
        self.add(
            name,
            severity,
            expected,
            actual,
            legacy_id=legacy_id,
            scope="user",
            ok=ok,
            detail=detail,
        )


def _sorted_keys(*maps: dict[int | None, Any]) -> list[int | None]:
    keys: set[int | None] = set().union(*maps)
    return sorted(keys, key=lambda k: (k is None, k or 0))


def _sum(side: _Side, field: str) -> int:
    return sum(getattr(a, field) for a in side.per_user.values())


def _compare_entries(out: _Out, lg: _Side, v3: _Side) -> None:
    empty = _Agg()
    for uid in _sorted_keys(lg.per_user, v3.per_user):
        a, b = lg.per_user.get(uid, empty), v3.per_user.get(uid, empty)
        out.user("entries_count", "blocking", uid, a.n, b.n)
        out.user("xp_sum", "blocking", uid, a.xp, b.xp)
        out.user("weight_g", "blocking", uid, a.grams, b.grams)
        out.user("min_at", "blocking", uid, a.min_at, b.min_at)
        out.user("max_at", "blocking", uid, a.max_at, b.max_at)
        out.user("occurred_at_checksum", "blocking", uid, a.epoch_sum, b.epoch_sum)
        out.user("coords_count", "blocking", uid, a.coords, b.coords)
    for dim in _LEGACY_DIMS:
        for uid in _sorted_keys(lg.dims[dim], v3.dims[dim]):
            out.user(
                f"{dim}_counts",
                "blocking",
                uid,
                dict(sorted(lg.dims[dim].get(uid, {}).items())),
                dict(sorted(v3.dims[dim].get(uid, {}).items())),
            )

    out.add("entries_total", "blocking", _sum(lg, "n"), _sum(v3, "n"))
    out.add("xp_total", "blocking", _sum(lg, "xp"), _sum(v3, "xp"))
    out.add("weight_g_total", "blocking", _sum(lg, "grams"), _sum(v3, "grams"))
    out.add("active_users", "blocking", len(lg.per_user), len(v3.per_user))
    missing, extra = lg.ids - v3.ids, v3.ids - lg.ids
    out.add(
        "entry_ids",
        "blocking",
        len(lg.ids),
        len(v3.ids),
        ok=not missing and not extra,
        detail=f"missing_in_v3={len(missing)} extra_in_v3={len(extra)}",
    )


def _compare_legacy_unlocks(
    out: _Out, lg: _Side, v3: _Side, catalog: set[str], legacy_unknown: Counter[str]
) -> None:
    in_catalog = {
        uid: {c: at for c, at in codes.items() if c in catalog} for uid, codes in lg.unlocks.items()
    }
    for uid in _sorted_keys(in_catalog, v3.unlocks):
        want, got = in_catalog.get(uid, {}), v3.unlocks.get(uid, {})
        missing = sorted(want.keys() - got.keys())
        extra = sorted(got.keys() - want.keys())
        changed = sorted(c for c in want.keys() & got.keys() if want[c] != got[c])
        out.user(
            "legacy_unlocks",
            "blocking",
            uid,
            len(want),
            len(got),
            ok=not (missing or extra or changed),
            detail=f"missing={missing} extra={extra} unlocked_at_changed={changed}"
            if missing or extra or changed
            else "",
        )
    out.add(
        "legacy_unlocks_not_in_catalog",
        "info",
        0,
        sum(legacy_unknown.values()),
        detail=_fmt_counts(legacy_unknown),
    )


def _compare_histograms(out: _Out, lg: _Side, v3: _Side) -> None:
    pu, pr = _peak(v3.hist_utc), _peak(v3.hist_rome)
    out.add("hour_histogram_utc", "info", lg.hist_utc, v3.hist_utc, detail=f"peak_utc={pu}")
    out.add("hour_histogram_rome", "info", lg.hist_rome, v3.hist_rome, detail=f"peak_rome={pr}")
    out.add(
        "peak_hour_rome",
        "info",
        "7-9",
        pr,
        ok=pr in PEAK_ROME_HOURS,
        detail=f"peak_utc={pu} peak_rome={pr}",
    )


_COUNT_DIMS = ("consistency", "size", "shape", "location")


def _compare_stats(out: _Out, v3_conn: Connection, season_id: int, users: dict[int, int | None]):
    p = {"sid": season_id}
    live = "season_id = :sid AND deleted_at IS NULL"
    recalc = {
        r[0]: (r[1], r[2], r[3])
        for r in v3_conn.execute(
            text(
                "SELECT user_id, count(*), coalesce(sum(xp_awarded), 0),"
                f" coalesce(sum(weight_g), 0) FROM poop_entry WHERE {live} GROUP BY user_id"
            ),
            p,
        )
    }
    stored = {
        r[0]: (r[1], r[2], r[3], r[4], r[5])
        for r in v3_conn.execute(
            text(
                "SELECT user_id, total, xp, weight_g, streak_max, counts FROM user_season_stats"
                " WHERE season_id = :sid"
            ),
            p,
        )
    }
    # Longest run of consecutive Rome days: days minus their rank is constant inside a run.
    streaks = {
        r[0]: r[1]
        for r in v3_conn.execute(
            text(
                "SELECT user_id, max(run) FROM ("
                " SELECT user_id, count(DISTINCT local_date) AS run FROM ("
                "  SELECT user_id, local_date, local_date - (dense_rank() OVER"
                "   (PARTITION BY user_id ORDER BY local_date))::int AS grp"
                f"  FROM poop_entry WHERE {live}) d GROUP BY user_id, grp) g GROUP BY user_id"
            ),
            p,
        )
    }
    counts: dict[int, dict[str, dict[str, int]]] = {}
    for dim in _COUNT_DIMS:
        for uid, key, n in v3_conn.execute(
            text(
                f"SELECT user_id, {dim}, count(*) FROM poop_entry"
                f" WHERE {live} AND {dim} IS NOT NULL GROUP BY 1, 2"
            ),
            p,
        ):
            counts.setdefault(uid, {d: {} for d in _COUNT_DIMS})[dim][key] = n

    for uid in sorted(recalc.keys() | stored.keys()):
        legacy_id = users.get(uid)
        note = "" if legacy_id is not None else f"native app_user id={uid}"
        want = recalc.get(uid, (0, 0, 0))
        row = stored.get(uid)
        got = row[:3] if row else (None, None, None)
        for i, name in enumerate(("stats_total", "stats_xp", "stats_weight_g")):
            out.user(name, "blocking", legacy_id, want[i], got[i], detail=note)
        out.user(
            "stats_streak_max", "info", legacy_id, streaks.get(uid, 0), row[3] if row else None
        )
        want_counts = counts.get(uid, {d: {} for d in _COUNT_DIMS})
        got_counts = (
            {d: dict(sorted(row[4].get(d, {}).items())) for d in _COUNT_DIMS} if row else None
        )
        out.user(
            "stats_counts",
            "info",
            legacy_id,
            {d: dict(sorted(want_counts[d].items())) for d in _COUNT_DIMS},
            got_counts,
        )


def _compare_unlock_sources(out: _Out, v3_conn: Connection, season_id: int, legacy_n: int) -> None:
    rows = v3_conn.execute(
        text(
            "SELECT code, count(*) FROM user_achievement"
            " WHERE season_id = :sid AND source = 'engine' GROUP BY code"
        ),
        {"sid": season_id},
    )
    engine_only = Counter({code: n for code, n in rows})
    out.add(
        "engine_only_unlocks",
        "info",
        0,
        sum(engine_only.values()),
        detail=f"legacy_unlocks_total={legacy_n} engine: {_fmt_counts(engine_only)}",
    )


def _compare_users(out: _Out, src: Connection, v3_conn: Connection) -> None:
    legacy = {r[0]: r[1] for r in src.execute(text('SELECT id, telegram_id FROM "user"'))}
    ported = {
        r[0]: r[1]
        for r in v3_conn.execute(
            text("SELECT legacy_id, telegram_id FROM app_user WHERE legacy_id IS NOT NULL")
        )
    }
    missing, extra = legacy.keys() - ported.keys(), ported.keys() - legacy.keys()
    changed = sum(1 for k in legacy.keys() & ported.keys() if legacy[k] != ported[k])
    out.add(
        "users_ported",
        "blocking",
        len(legacy),
        len(ported),
        ok=not (missing or extra or changed),
        detail=(
            f"missing_in_v3={len(missing)} extra_in_v3={len(extra)} telegram_id_changed={changed}"
        ),
    )


def _compare_userstats(out: _Out, src: Connection) -> None:
    entries = {
        r[0]: (r[1], r[2])
        for r in src.execute(
            text("SELECT user_id, count(*), coalesce(sum(xp_awarded), 0) FROM poopentry GROUP BY 1")
        )
    }
    stats = {
        r[0]: (r[1], r[2])
        for r in src.execute(text("SELECT user_id, total_poops, xp_total FROM userstats"))
    }
    for uid in sorted(entries.keys() | stats.keys()):
        n, xp = entries.get(uid, (0, 0))
        total, xp_total = stats.get(uid, (None, None))
        out.user("userstats_total_poops_lifetime", "info", uid, n, total)
        out.user("userstats_xp_total_lifetime", "info", uid, xp, xp_total)


def _season_checks(
    out: _Out,
    v3_conn: Connection,
    season: Any,
    lg: _Side,
    v3: _Side,
    legacy_total: int,
    legacy_utc_grams: int,
) -> None:
    p = {"sid": season.id}
    # The comparison window is the season row itself; this only flags a row that is not the
    # Rome calendar year it is expected to be.
    out.add(
        "season_bounds",
        "blocking",
        (
            dt.datetime(season.year, 1, 1, tzinfo=ROME).astimezone(dt.UTC),
            dt.datetime(season.year + 1, 1, 1, tzinfo=ROME).astimezone(dt.UTC),
        ),
        (season.starts_at.astimezone(dt.UTC), season.ends_at.astimezone(dt.UTC)),
    )
    outside = v3_conn.execute(
        text(
            "SELECT count(*) FROM poop_entry WHERE season_id = :sid AND deleted_at IS NULL"
            " AND NOT (occurred_at >= :start AND occurred_at < :end)"
        ),
        p | {"start": season.starts_at, "end": season.ends_at},
    ).scalar_one()
    out.add("entries_outside_season_window", "blocking", 0, outside)
    leaked = v3_conn.execute(
        text(
            "SELECT count(*) FROM poop_entry WHERE season_id = :sid AND deleted_at IS NULL"
            " AND legacy_id IS NOT NULL AND location = 'casa'"
            " AND (lat IS NOT NULL OR lng IS NOT NULL)"
        ),
        p,
    ).scalar_one()
    out.add("home_coords_in_v3", "blocking", 0, leaked)

    native, deleted, user_deleted = v3_conn.execute(
        text(
            "SELECT count(*) FILTER (WHERE legacy_id IS NULL AND deleted_at IS NULL),"
            " count(*) FILTER (WHERE legacy_id IS NOT NULL AND deleted_by = 'porting'),"
            " count(*) FILTER (WHERE legacy_id IS NOT NULL AND deleted_by = 'user')"
            " FROM poop_entry WHERE season_id = :sid"
        ),
        p,
    ).one()
    out.add("v3_native_entries", "info", 0, native)
    out.add("v3_soft_deleted_legacy_entries", "info", 0, deleted)
    out.add(
        "v3_user_deleted_legacy_entries",
        "info",
        0,
        user_deleted,
        detail="legacy entries deleted by the user in v3: they show up as blocking MISMATCH",
    )

    out.add("legacy_entries_other_years", "info", 0, legacy_total - _sum(lg, "n"))
    out.add(
        "weight_g_total_legacy_utc_year",
        "info",
        legacy_utc_grams,
        _sum(v3, "grams"),
        detail="literal get_bucket_stats_by_year window (UTC year) vs v3 Rome-year season",
    )


def reconcile(source_engine: Engine, target_engine: Engine, year: int) -> list[Check]:
    """Compare legacy and v3 for one season year. Never writes to either database."""
    out = _Out(year)

    with target_engine.connect() as t_conn, source_engine.connect() as s_conn:
        _begin_readonly(t_conn)
        _begin_readonly(s_conn)
        try:
            season = t_conn.execute(
                text("SELECT id, year, starts_at, ends_at FROM season WHERE year = :y"),
                {"y": year},
            ).one_or_none()
            if season is None:
                out.add("season_exists", "blocking", True, False)
                return out.checks

            lg = _read_legacy(s_conn, season.starts_at, season.ends_at)
            v3, users = _read_v3(t_conn, year, season.id)
            catalog = {
                r[0]
                for r in t_conn.execute(
                    text("SELECT code FROM achievement_def WHERE season_id = :sid"),
                    {"sid": season.id},
                )
            }
            legacy_unknown: Counter[str] = Counter()
            for codes in lg.unlocks.values():
                legacy_unknown.update(c for c in codes if c not in catalog)
            utc_grams = s_conn.execute(
                text(
                    f"SELECT coalesce(sum({_LEGACY_GRAMS_SQL}), 0) FROM poopentry"
                    " WHERE created_at >= :a AND created_at < :b"
                ),
                {"a": dt.datetime(year, 1, 1), "b": dt.datetime(year + 1, 1, 1)},
            ).scalar_one()
            legacy_total = s_conn.execute(text("SELECT count(*) FROM poopentry")).scalar_one()

            _compare_entries(out, lg, v3)
            _compare_legacy_unlocks(out, lg, v3, catalog, legacy_unknown)
            _compare_stats(out, t_conn, season.id, users)
            _compare_unlock_sources(
                out, t_conn, season.id, sum(len(c) for c in lg.unlocks.values())
            )
            _compare_users(out, s_conn, t_conn)
            _compare_userstats(out, s_conn)
            _compare_histograms(out, lg, v3)
            _season_checks(out, t_conn, season, lg, v3, legacy_total, utc_grams)
        finally:
            t_conn.rollback()
            s_conn.rollback()
    return out.checks
