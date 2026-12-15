from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass

from sqlalchemy import and_, case, or_, select, true
from sqlalchemy.orm import Session

from app.models import AppUser, PoopEntry
from app.services.feed import Author

# Another player's home, or a friend's: the places the group map must never show.
PRIVATE_LOCATIONS = ("casa", "ospite")
MAX_ROWS = 5000


@dataclass(frozen=True, slots=True)
class GeoPoint:
    public_id: uuid.UUID
    author: Author
    lat: float
    lng: float
    occurred_at: dt.datetime
    local_date: dt.date
    consistency: str
    size: str
    location: str
    xp: int
    note: str | None
    tags: list[str]


def list_points(
    session: Session, user_id: int, season_id: int, *, group: bool, members_only: bool
) -> list[GeoPoint]:
    """The caller's entries with a position and, when `group`, every other member's.

    One query, newest first. The caller's own entries are all there, homes and private notes
    included. Another player's are exact but never a home-like place, and their private note is
    turned to NULL by the database, so it never reaches the application.
    """
    mine = PoopEntry.user_id == user_id
    others = and_(
        PoopEntry.location.not_in(PRIVATE_LOCATIONS),
        AppUser.is_member.is_(True) if members_only else true(),
    )
    rows = session.execute(
        select(
            PoopEntry.public_id,
            AppUser.handle,
            AppUser.username,
            AppUser.first_name,
            AppUser.photo_url,
            mine.label("is_me"),
            PoopEntry.lat,
            PoopEntry.lng,
            PoopEntry.occurred_at,
            PoopEntry.local_date,
            PoopEntry.consistency,
            PoopEntry.size,
            PoopEntry.location,
            PoopEntry.xp_awarded,
            case((or_(mine, PoopEntry.note_private.is_(False)), PoopEntry.note), else_=None).label(
                "note"
            ),
            PoopEntry.tags,
        )
        .join(AppUser, AppUser.id == PoopEntry.user_id)
        .where(
            PoopEntry.season_id == season_id,
            PoopEntry.deleted_at.is_(None),
            PoopEntry.lat.is_not(None),
            PoopEntry.lng.is_not(None),
            or_(mine, others) if group else mine,
        )
        .order_by(PoopEntry.occurred_at.desc(), PoopEntry.id.desc())
        .limit(MAX_ROWS)
    )
    return [
        GeoPoint(
            public_id=r.public_id,
            author=Author(r.handle, r.username, r.first_name, r.photo_url, r.is_me),
            lat=r.lat,
            lng=r.lng,
            occurred_at=r.occurred_at,
            local_date=r.local_date,
            consistency=r.consistency,
            size=r.size,
            location=r.location,
            xp=r.xp_awarded,
            note=r.note,
            tags=list(r.tags),
        )
        for r in rows
    ]
