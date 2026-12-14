from __future__ import annotations

import datetime as dt
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from app.gamification import SeasonConfig
from app.gamification.config import AchievementDef
from app.models import PoopEntry
from app.services.arena import Standing

# The zone poop_entry.local_date is generated with: hours must be read in the same one.
LOCAL_TZ = "Europe/Rome"
PCT_DECIMALS = 1


@dataclass(frozen=True, slots=True)
class Rhythm:
    active_days: int
    busiest_day: tuple[dt.date, int] | None
    busiest_month: tuple[int, int] | None
    busiest_hour: tuple[int, int] | None


def _busiest[K: (int, dt.date)](counts: Mapping[K, int]) -> tuple[K, int] | None:
    # Most entries, then the earliest: a tie never depends on dict or row order.
    return min(counts.items(), key=lambda kv: (-kv[1], kv[0])) if counts else None


def rhythm_of(session: Session, season_id: int, user_id: int) -> Rhythm:
    """When the caller logs: one grouped scan of their live entries of the season."""
    hour = cast(func.extract("hour", func.timezone(LOCAL_TZ, PoopEntry.occurred_at)), Integer)
    rows = session.execute(
        select(PoopEntry.local_date, hour.label("hour"), func.count().label("n"))
        .where(
            PoopEntry.season_id == season_id,
            PoopEntry.user_id == user_id,
            PoopEntry.deleted_at.is_(None),
        )
        .group_by(PoopEntry.local_date, hour)
    ).all()
    by_day: Counter[dt.date] = Counter()
    by_month: Counter[int] = Counter()
    by_hour: Counter[int] = Counter()
    for day, h, n in rows:
        by_day[day] += n
        by_month[day.month] += n
        by_hour[h] += n
    return Rhythm(
        active_days=len(by_day),
        busiest_day=_busiest(by_day),
        busiest_month=_busiest(by_month),
        busiest_hour=_busiest(by_hour),
    )


def top_trophy(
    cfg: SeasonConfig, unlocked: Collection[str], rarity: Mapping[str, float] | None
) -> AchievementDef | None:
    """The rarest trophy the caller holds; the harder one (higher sort) wins a tie."""
    held = [a for a in cfg.achievements if a.code in unlocked]
    return min(
        held,
        key=lambda a: ((rarity or {}).get(a.code, 0.0), -a.sort, a.code),
        default=None,
    )


def beats_pct(table: Sequence[Standing], me: Standing) -> dict[str, float] | None:
    """Percent of the other players strictly below the caller on each metric."""
    others = [s for s in table if s.user_id != me.user_id]
    if not others:
        return None
    metrics = {
        "kg": "weight_g",
        "entries": "entries",
        "xp": "xp",
        "streak_max": "streak_max",
    }
    return {
        key: round(
            100 * sum(getattr(o, attr) < getattr(me, attr) for o in others) / len(others),
            PCT_DECIMALS,
        )
        for key, attr in metrics.items()
    }
