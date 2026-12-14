from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.gamification import AchievementDef as AchievementCfg
from app.gamification import SeasonConfig, load_season_config
from app.gamification.config import SEASONS_DIR
from app.models import AchievementDef, Season


@dataclass(slots=True)
class CatalogChanges:
    season_updated: bool = False
    defs_inserted: int = 0
    defs_updated: int = 0


def _snapshot(year: int) -> dict[str, Any]:
    return json.loads((SEASONS_DIR / f"{year}.json").read_text(encoding="utf-8"))


def sync_season_catalog(
    session: Session, season: Season, cfg: SeasonConfig, *, overwrite: bool
) -> CatalogChanges:
    """Mirror the season JSON into `season.config` and `achievement_def`.

    overwrite=True (porting) also realigns an existing snapshot and existing definitions.
    overwrite=False (app writes) only fills what is missing, so a running season is never
    rewritten under users' feet.
    """
    changes = CatalogChanges()
    if overwrite:
        existing = {
            d.code: d
            for d in session.scalars(
                select(AchievementDef).where(AchievementDef.season_id == season.id)
            )
        }
        codes = set(existing)
    else:
        existing = {}
        codes = set(
            session.scalars(
                select(AchievementDef.code).where(AchievementDef.season_id == season.id)
            )
        )
    missing = [a for a in cfg.achievements if a.code not in codes]

    snapshot = _snapshot(season.year) if overwrite else None
    stale = season.config != snapshot if overwrite else not season.config
    if not (overwrite or stale or missing):
        return changes
    snapshot = snapshot if snapshot is not None else _snapshot(season.year)

    if stale:
        season.config = snapshot
        changes.season_updated = True
        session.flush()

    raw = {a["code"]: a for a in snapshot["achievements"]}

    def values(a: AchievementCfg) -> dict[str, Any]:
        return {
            "title": a.title,
            "emoji": a.emoji,
            "description": a.description,
            "hidden": a.hidden,
            "condition": raw[a.code]["condition"],
            "sort": a.sort,
        }

    if missing:
        # ON CONFLICT: two first writers of a new season may both see the catalog incomplete.
        session.execute(
            pg_insert(AchievementDef)
            .values([{"season_id": season.id, "code": a.code, **values(a)} for a in missing])
            .on_conflict_do_nothing(index_elements=["season_id", "code"])
        )
        changes.defs_inserted = len(missing)
    for a in cfg.achievements:
        current = existing.get(a.code)
        if current is None:
            continue
        new = values(a)
        if any(getattr(current, k) != v for k, v in new.items()):
            for k, v in new.items():
                setattr(current, k, v)
            changes.defs_updated += 1
    session.flush()
    return changes


def ensure_season_catalog(session: Session, season: Season) -> CatalogChanges:
    """Idempotent: writes the snapshot and definitions of `season` only where missing."""
    return sync_season_catalog(session, season, load_season_config(season.year), overwrite=False)
