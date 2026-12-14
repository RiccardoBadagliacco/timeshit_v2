from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select, true
from sqlalchemy.orm import Session

from app.models import AppUser, UserSeasonStats

PODIUM_SIZE = 3
GRAMS_PER_KG = 1000

Direction = Literal["above", "below"]
Goal = Literal["podium", "first_place", "overtake", "defend"]


@dataclass(frozen=True, slots=True)
class Standing:
    """One active player of a season. `user_id` is internal and must never be serialised."""

    rank: int
    user_id: int
    handle: uuid.UUID
    username: str | None
    first_name: str | None
    photo_url: str | None
    weight_g: int
    entries: int
    xp: int
    streak_max: int


@dataclass(frozen=True, slots=True)
class Rivalry:
    other: Standing
    gap_g: int
    direction: Direction
    goal: Goal
    progress: float


def kg_of(grams: int) -> float:
    return round(grams / GRAMS_PER_KG, 3)


def ratio(part: int, whole: int) -> float:
    return round(part / whole, 4) if whole > 0 else 1.0


def standings(session: Session, season_id: int, *, members_only: bool = True) -> list[Standing]:
    """Players of the season with a live entry, best first; `members_only` for the running season.

    An archived season is history: whoever played it stays in it after leaving the group.

    One query on the derived stats: ranking is by kg, then entries, then xp, and the internal id
    settles what is left so the order never depends on the planner. Ranks are therefore unique.
    """
    rows = session.execute(
        select(
            AppUser.id,
            AppUser.handle,
            AppUser.username,
            AppUser.first_name,
            AppUser.photo_url,
            UserSeasonStats.weight_g,
            UserSeasonStats.total,
            UserSeasonStats.xp,
            UserSeasonStats.streak_max,
        )
        .join(AppUser, AppUser.id == UserSeasonStats.user_id)
        .where(
            UserSeasonStats.season_id == season_id,
            UserSeasonStats.total > 0,
            AppUser.is_member.is_(True) if members_only else true(),
        )
        .order_by(
            UserSeasonStats.weight_g.desc(),
            UserSeasonStats.total.desc(),
            UserSeasonStats.xp.desc(),
            AppUser.id,
        )
    )
    return [
        Standing(
            rank=rank,
            user_id=r.id,
            handle=r.handle,
            username=r.username,
            first_name=r.first_name,
            photo_url=r.photo_url,
            weight_g=r.weight_g,
            entries=r.total,
            xp=r.xp,
            streak_max=r.streak_max,
        )
        for rank, r in enumerate(rows, 1)
    ]


def standing_of(table: Sequence[Standing], user_id: int) -> Standing | None:
    return next((s for s in table if s.user_id == user_id), None)


def _between(me: Standing, other: Standing, direction: Direction, goal: Goal) -> Rivalry:
    lower, upper = sorted((me.weight_g, other.weight_g))
    return Rivalry(
        other=other,
        gap_g=upper - lower,
        direction=direction,
        goal=goal,
        progress=ratio(lower, upper),
    )


def rivals(table: Sequence[Standing], me: Standing | None) -> tuple[Rivalry | None, Rivalry | None]:
    """(rival, chaser): who to overtake and who is on the caller's heels.

    The rival is the player just above the caller; the first player has nobody above, so the one
    just below becomes the rival (to defend against) and there is no separate chaser.
    """
    if me is None:
        return None, None
    below = table[me.rank] if me.rank < len(table) else None
    if me.rank == 1:
        return (_between(me, below, "below", "defend") if below else None), None
    above = table[me.rank - 2]
    goal: Goal = (
        "first_place" if above.rank == 1 else "podium" if above.rank == PODIUM_SIZE else "overtake"
    )
    chaser = _between(me, below, "below", "defend") if below else None
    return _between(me, above, "above", goal), chaser


def podium_gap_g(table: Sequence[Standing], me: Standing | None) -> int | None:
    """Grams between the caller and the last podium place, None when already on the podium."""
    if me is None or me.rank <= PODIUM_SIZE or len(table) < PODIUM_SIZE:
        return None
    return table[PODIUM_SIZE - 1].weight_g - me.weight_g


def find_opponent(table: Sequence[Standing], token: str, me_id: int) -> Standing | None:
    """Match a public handle, else a username (case-insensitive, optional leading @)."""
    try:
        handle: uuid.UUID | None = uuid.UUID(token)
    except ValueError:
        handle = None
    username = token.removeprefix("@").casefold() or None
    return next(
        (
            s
            for s in table
            if s.user_id != me_id
            and (
                s.handle == handle
                or (username is not None and (s.username or "").casefold() == username)
            )
        ),
        None,
    )
