import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth.deps import CurrentUser, rate_limit_write
from app.routes.common import write_busy
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession, resolve_season_or_404
from app.schemas.feed import (
    FeedAuthorOut,
    FeedItemOut,
    FeedOut,
    ReactionCode,
    ReactionOut,
    ReactionsOut,
)
from app.services import entries as entries_svc
from app.services import feed as svc

router = APIRouter(prefix="/feed", tags=["feed"])

LimitQuery = Annotated[int, Query(ge=1, le=svc.MAX_PAGE_SIZE)]
CursorQuery = Annotated[str | None, Query(max_length=32)]


def _reactions(summary: list[svc.ReactionCount]) -> list[ReactionOut]:
    return [ReactionOut(emoji=r.emoji, count=r.count, mine=r.mine) for r in summary]


def _item(entry: svc.FeedEntry, reactions: list[svc.ReactionCount]) -> FeedItemOut:
    a = entry.author
    return FeedItemOut(
        id=entry.public_id,
        author=FeedAuthorOut(
            handle=a.handle,
            username=a.username,
            first_name=a.first_name,
            photo_url=a.photo_url,
            is_me=a.is_me,
        ),
        occurred_at=entry.occurred_at,
        local_date=entry.local_date,
        consistency=entry.consistency,
        size=entry.size,
        shape=entry.shape,
        location=entry.location,
        xp=entry.xp,
        note=entry.note,
        tags=entry.tags,
        reactions=_reactions(reactions),
    )


@router.get("", response_model=FeedOut)
def get_feed(
    user: CurrentUser,
    session: DbSession,
    now: Now,
    season: SeasonParam = None,
    cursor: CursorQuery = None,
    limit: LimitQuery = svc.DEFAULT_PAGE_SIZE,
) -> FeedOut:
    row = resolve_season_or_404(session, season, now)
    try:
        after = None if cursor is None else svc.decode_cursor(cursor)
    except svc.InvalidCursor:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="invalid_cursor"
        ) from None
    page = svc.list_feed(
        session,
        user.id,
        row.id,
        members_only=row.ends_at > now,
        limit=limit,
        cursor=after,
    )
    return FeedOut(
        season=row.year,
        items=[_item(e, page.reactions[e.entry_id]) for e in page.entries],
        next_cursor=page.next_cursor,
    )


def _react(
    user: CurrentUser,
    session: DbSession,
    now: Now,
    entry_public_id: uuid.UUID,
    emoji: ReactionCode,
    *,
    present: bool,
) -> ReactionsOut:
    user_id = user.id
    try:
        with entries_svc.write_transaction(session):
            summary = svc.set_reaction(
                session, user_id, entry_public_id, emoji, present=present, now=now
            )
    except entries_svc.EntryNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="entry_not_found") from None
    except entries_svc.SeasonClosed:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="season_closed") from None
    except entries_svc.WriteBusy:
        raise write_busy() from None
    return ReactionsOut(id=entry_public_id, reactions=_reactions(summary))


@router.put(
    "/{entry_public_id}/reactions/{emoji}",
    response_model=ReactionsOut,
    dependencies=[Depends(rate_limit_write)],
)
def add_reaction(
    entry_public_id: uuid.UUID, emoji: ReactionCode, user: CurrentUser, session: DbSession, now: Now
) -> ReactionsOut:
    return _react(user, session, now, entry_public_id, emoji, present=True)


@router.delete(
    "/{entry_public_id}/reactions/{emoji}",
    response_model=ReactionsOut,
    dependencies=[Depends(rate_limit_write)],
)
def remove_reaction(
    entry_public_id: uuid.UUID, emoji: ReactionCode, user: CurrentUser, session: DbSession, now: Now
) -> ReactionsOut:
    return _react(user, session, now, entry_public_id, emoji, present=False)
