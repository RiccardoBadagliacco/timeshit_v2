from __future__ import annotations

import datetime as dt
import math
import uuid
from dataclasses import dataclass

from sqlalchemy import Integer, cast, distinct, func, literal_column, select, true
from sqlalchemy.orm import Session

from app.models import AppUser, PoopEntry

# Another player's home, or a friend's: the places the group map must never show, not even coarsely.
PRIVATE_LOCATIONS = ("casa", "ospite")
# About 500 m of latitude; the longitude step widens with the latitude band to stay near 500 m.
CELL_LAT_DEG = 0.0045
CELL_SIZE_M = 500
# A cell is shown only when this many distinct other players have entries in it.
MIN_PLAYERS_PER_CELL = 2
MAX_ROWS = 5000
_MIN_COS = 0.01


@dataclass(frozen=True, slots=True)
class OwnPoint:
    public_id: uuid.UUID
    lat: float
    lng: float
    location: str
    local_date: dt.date


@dataclass(frozen=True, slots=True)
class Cell:
    lat: float
    lng: float
    count: int


def lng_step_deg(lat_center: float) -> float:
    return CELL_LAT_DEG / max(math.cos(math.radians(lat_center)), _MIN_COS)


def cell_center(row: int, col: int) -> tuple[float, float]:
    """Centre of a grid cell: a function of the cell alone, so it says nothing of the entries."""
    lat = (row + 0.5) * CELL_LAT_DEG
    lng = (col + 0.5) * lng_step_deg(lat)
    return round(max(-90.0, min(90.0, lat)), 5), round(max(-180.0, min(180.0, lng)), 5)


def own_points(session: Session, user_id: int, season_id: int) -> list[OwnPoint]:
    rows = session.execute(
        select(
            PoopEntry.public_id,
            PoopEntry.lat,
            PoopEntry.lng,
            PoopEntry.location,
            PoopEntry.local_date,
        )
        .where(
            PoopEntry.user_id == user_id,
            PoopEntry.season_id == season_id,
            PoopEntry.deleted_at.is_(None),
            PoopEntry.lat.is_not(None),
            PoopEntry.lng.is_not(None),
        )
        .order_by(PoopEntry.occurred_at.desc(), PoopEntry.id.desc())
        .limit(MAX_ROWS)
    )
    return [OwnPoint(r.public_id, r.lat, r.lng, r.location, r.local_date) for r in rows]


def group_cells(
    session: Session, user_id: int, season_id: int, *, members_only: bool
) -> list[Cell]:
    """Other players' entries snapped onto the grid; only aggregates ever leave the database.

    The caller's own entries are left out first, so what a cell holds does not depend on them.
    Home-like places are left out entirely, and a cell with fewer than MIN_PLAYERS_PER_CELL
    distinct players is dropped: a lone player's spot would give them away.
    """
    step = literal_column(repr(CELL_LAT_DEG))
    band = cast(func.floor(PoopEntry.lat / step), Integer).label("band")
    entries = (
        select(PoopEntry.user_id.label("uid"), PoopEntry.lng.label("lng"), band)
        .join(AppUser, AppUser.id == PoopEntry.user_id)
        .where(
            PoopEntry.season_id == season_id,
            PoopEntry.deleted_at.is_(None),
            PoopEntry.lat.is_not(None),
            PoopEntry.lng.is_not(None),
            PoopEntry.user_id != user_id,
            PoopEntry.location.not_in(PRIVATE_LOCATIONS),
            AppUser.is_member.is_(True) if members_only else true(),
        )
        .subquery()
    )
    lng_step = step / func.greatest(
        func.cos(func.radians((entries.c.band + 0.5) * step)), literal_column(repr(_MIN_COS))
    )
    column = cast(func.floor(entries.c.lng / lng_step), Integer).label("col")
    rows = session.execute(
        select(entries.c.band, column, func.count().label("n"))
        .group_by(entries.c.band, column)
        .having(func.count(distinct(entries.c.uid)) >= MIN_PLAYERS_PER_CELL)
        .order_by(entries.c.band, column)
        .limit(MAX_ROWS)
    )
    return [Cell(*cell_center(r.band, r.col), r.n) for r in rows]
