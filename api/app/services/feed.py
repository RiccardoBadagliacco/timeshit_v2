from __future__ import annotations

import base64
import binascii
import datetime as dt
import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import case, delete, func, select, text, true, tuple_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.db_locks import lock_shared_for_app_write
from app.models import AppUser, EntryReaction, PoopEntry, Season
from app.schemas.feed import REACTIONS
from app.services import entries as entries_svc
from app.services.seasons import is_writable

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 50
_CURSOR_BYTES = 16


class InvalidCursor(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Author:
    handle: uuid.UUID
    username: str | None
    first_name: str | None
    photo_url: str | None
    is_me: bool


@dataclass(frozen=True, slots=True)
class ReactionCount:
    emoji: str
    count: int
    mine: bool


@dataclass(frozen=True, slots=True)
class FeedEntry:
    """One post. `entry_id` is internal: it keys the reactions and is never serialised."""

    entry_id: int
    public_id: uuid.UUID
    author: Author
    occurred_at: dt.datetime
    local_date: dt.date
    consistency: str
    size: str
    shape: str | None
    location: str
    xp: int
    note: str | None
    tags: list[str]


@dataclass(frozen=True, slots=True)
class FeedPage:
    entries: list[FeedEntry]
    reactions: dict[int, list[ReactionCount]]
    next_cursor: str | None


def encode_cursor(public_id: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(public_id.bytes).rstrip(b"=").decode()


def decode_cursor(cursor: str) -> uuid.UUID:
    try:
        raw = base64.b64decode(cursor.encode("ascii") + b"==", altchars=b"-_", validate=True)
    except (binascii.Error, UnicodeEncodeError):
        raise InvalidCursor from None
    if len(raw) != _CURSOR_BYTES or encode_cursor(uuid.UUID(bytes=raw)) != cursor:
        raise InvalidCursor
    return uuid.UUID(bytes=raw)


def _after(cursor: uuid.UUID, season_id: int):
    # The position of the cursor entry is read in the same statement, so the cursor carries
    # no internal id. Soft-deleted entries keep their row, so a page served earlier still resumes.
    # The season scope makes a cursor taken from another season point nowhere.
    anchor = (
        select(PoopEntry.occurred_at, PoopEntry.id)
        .where(PoopEntry.public_id == cursor, PoopEntry.season_id == season_id)
        .scalar_subquery()
    )
    return tuple_(PoopEntry.occurred_at, PoopEntry.id) < anchor


def list_feed(
    session: Session,
    user_id: int,
    season_id: int,
    *,
    members_only: bool,
    limit: int,
    cursor: uuid.UUID | None,
) -> FeedPage:
    """Newest first. Two queries whatever the page size: the posts, then every reaction count.

    A private note is never selected: the CASE hands the database's NULL to the application.
    """
    query = (
        select(
            PoopEntry.id,
            PoopEntry.public_id,
            AppUser.handle,
            AppUser.username,
            AppUser.first_name,
            AppUser.photo_url,
            (PoopEntry.user_id == user_id).label("is_me"),
            PoopEntry.occurred_at,
            PoopEntry.local_date,
            PoopEntry.consistency,
            PoopEntry.size,
            PoopEntry.shape,
            PoopEntry.location,
            PoopEntry.xp_awarded,
            case((PoopEntry.note_private.is_(False), PoopEntry.note), else_=None).label("note"),
            PoopEntry.tags,
        )
        .join(AppUser, AppUser.id == PoopEntry.user_id)
        .where(
            PoopEntry.season_id == season_id,
            PoopEntry.deleted_at.is_(None),
            AppUser.is_member.is_(True) if members_only else true(),
        )
        .order_by(PoopEntry.occurred_at.desc(), PoopEntry.id.desc())
        .limit(limit + 1)
    )
    if cursor is not None:
        query = query.where(_after(cursor, season_id))
    rows = session.execute(query).all()
    page, has_more = rows[:limit], len(rows) > limit
    entries = [
        FeedEntry(
            entry_id=r.id,
            public_id=r.public_id,
            author=Author(r.handle, r.username, r.first_name, r.photo_url, r.is_me),
            occurred_at=r.occurred_at,
            local_date=r.local_date,
            consistency=r.consistency,
            size=r.size,
            shape=r.shape,
            location=r.location,
            xp=r.xp_awarded,
            note=r.note,
            tags=list(r.tags),
        )
        for r in page
    ]
    return FeedPage(
        entries=entries,
        reactions=reaction_summaries(
            session, [e.entry_id for e in entries], user_id, members_only=members_only
        ),
        next_cursor=encode_cursor(entries[-1].public_id) if has_more else None,
    )


def reaction_summaries(
    session: Session, entry_ids: Sequence[int], user_id: int, *, members_only: bool
) -> dict[int, list[ReactionCount]]:
    """Per entry, every allowed reaction in a fixed order, zero counts included."""
    counts: dict[int, dict[str, tuple[int, bool]]] = defaultdict(dict)
    if entry_ids:
        rows = session.execute(
            select(
                EntryReaction.entry_id,
                EntryReaction.emoji,
                func.count().label("n"),
                func.bool_or(EntryReaction.user_id == user_id).label("mine"),
            )
            .join(AppUser, AppUser.id == EntryReaction.user_id)
            .where(
                EntryReaction.entry_id.in_(entry_ids),
                AppUser.is_member.is_(True) if members_only else true(),
            )
            .group_by(EntryReaction.entry_id, EntryReaction.emoji)
        )
        for r in rows:
            counts[r.entry_id][r.emoji] = (r.n, r.mine)
    return {
        entry_id: [ReactionCount(e, *counts[entry_id].get(e, (0, False))) for e in REACTIONS]
        for entry_id in entry_ids
    }


def set_reaction(
    session: Session,
    user_id: int,
    entry_public_id: uuid.UUID,
    emoji: str,
    *,
    present: bool,
    now: dt.datetime,
) -> list[ReactionCount]:
    """Add (`present`) or remove the caller's reaction; repeating either is a no-op.

    The caller owns commit/rollback. Returns the entry's updated summary.
    """
    session.execute(text(f"SET LOCAL lock_timeout = '{entries_svc.WRITE_LOCK_TIMEOUT}'"))
    lock_shared_for_app_write(session)
    row = session.execute(
        select(PoopEntry.id, Season, AppUser.is_member)
        .join(Season, Season.id == PoopEntry.season_id)
        .join(AppUser, AppUser.id == PoopEntry.user_id)
        .where(PoopEntry.public_id == entry_public_id, PoopEntry.deleted_at.is_(None))
    ).one_or_none()
    # Same population rule as the feed: what it hides from the caller cannot be reacted to.
    running = row is not None and row.Season.ends_at > now
    if row is None or (running and not row.is_member):
        raise entries_svc.EntryNotFound
    if not is_writable(row.Season, now):
        raise entries_svc.SeasonClosed
    if present:
        session.execute(
            pg_insert(EntryReaction)
            .values(entry_id=row.id, user_id=user_id, emoji=emoji)
            .on_conflict_do_nothing()
        )
    else:
        session.execute(
            delete(EntryReaction).where(
                EntryReaction.entry_id == row.id,
                EntryReaction.user_id == user_id,
                EntryReaction.emoji == emoji,
            )
        )
    return reaction_summaries(session, [row.id], user_id, members_only=running)[row.id]
