from __future__ import annotations

import datetime as dt
from collections.abc import Collection
from dataclasses import dataclass

from sqlalchemy import func, select, true
from sqlalchemy.orm import Session

from app.gamification import EntryFact, SeasonConfig
from app.gamification.trophies import Progress, category_of, pick_targets
from app.models import AppUser, PoopEntry, UserAchievement, UserSeasonStats

RARITY_DECIMALS = 1


@dataclass(frozen=True, slots=True)
class UnlockRow:
    unlocked_at: dt.datetime
    source: str


@dataclass(frozen=True, slots=True)
class TargetInfo:
    code: str
    title: str
    emoji: str
    description: str
    category: str
    progress: Progress


def unlocks_of(session: Session, user_id: int, season_id: int) -> dict[str, UnlockRow]:
    rows = session.execute(
        select(UserAchievement.code, UserAchievement.unlocked_at, UserAchievement.source).where(
            UserAchievement.user_id == user_id, UserAchievement.season_id == season_id
        )
    )
    return {code: UnlockRow(at, source) for code, at, source in rows}


def count_unlocked(
    session: Session, user_id: int, season_id: int, codes: Collection[str]
) -> int:
    return session.scalar(
        select(func.count())
        .select_from(UserAchievement)
        .where(
            UserAchievement.user_id == user_id,
            UserAchievement.season_id == season_id,
            UserAchievement.code.in_(list(codes)),
        )
    )


def entry_facts(session: Session, user_id: int, season_id: int) -> list[EntryFact]:
    """The caller's live entries of one season, only the columns the engine replays."""
    rows = session.execute(
        select(
            PoopEntry.id,
            PoopEntry.occurred_at,
            PoopEntry.local_date,
            PoopEntry.consistency,
            PoopEntry.size,
            PoopEntry.shape,
            PoopEntry.location,
            PoopEntry.lat,
            PoopEntry.lng,
            PoopEntry.xp_awarded,
            PoopEntry.weight_g,
            PoopEntry.country_code,
        ).where(
            PoopEntry.user_id == user_id,
            PoopEntry.season_id == season_id,
            PoopEntry.deleted_at.is_(None),
        )
    )
    return [
        EntryFact(
            id=r.id,
            occurred_at=r.occurred_at,
            local_date=r.local_date,
            consistency=r.consistency,
            size=r.size,
            shape=r.shape,
            location=r.location,
            lat=r.lat,
            lng=r.lng,
            xp_awarded=r.xp_awarded,
            weight_g=r.weight_g,
            country_code=r.country_code,
        )
        for r in rows
    ]


def rarity_of(session: Session, season_id: int, *, members_only: bool) -> dict[str, float] | None:
    """Percent of the season's active players (with a live entry) holding each trophy.

    `members_only` follows the standings: the running season counts current members, an archived
    one counts everybody who played it.

    Both queries scan one season of a table that holds a few thousand rows at friend-group
    scale, so no extra index is kept for them. None when the season has no active player yet.
    """
    active = (
        select(UserSeasonStats.user_id)
        .join(AppUser, AppUser.id == UserSeasonStats.user_id)
        .where(
            UserSeasonStats.season_id == season_id,
            UserSeasonStats.total > 0,
            AppUser.is_member.is_(True) if members_only else true(),
        )
        .subquery()
    )
    n_active = session.scalar(select(func.count()).select_from(active))
    if not n_active:
        return None
    held = session.execute(
        select(UserAchievement.code, func.count())
        .where(
            UserAchievement.season_id == season_id,
            UserAchievement.user_id.in_(select(active.c.user_id)),
        )
        .group_by(UserAchievement.code)
    )
    return {code: round(100 * n / n_active, RARITY_DECIMALS) for code, n in held}


def build_targets(
    cfg: SeasonConfig, prog: dict[str, Progress], unlocked: Collection[str]
) -> list[TargetInfo]:
    return [
        TargetInfo(
            code=a.code,
            title=a.title,
            emoji=a.emoji,
            description=a.description,
            category=category_of(a),
            progress=prog[a.code],
        )
        for a in pick_targets(cfg, prog, unlocked)
    ]
