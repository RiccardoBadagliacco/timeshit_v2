"""Fixtures and seed helpers shared by the geo, feed and reactions API tests."""

import datetime as dt
import json
import re

from sqlalchemy.orm import Session

from app.models import AppUser, EntryReaction, PoopEntry
from app.services.seasons import season_by_year
from tests.api.test_entries_support import UTC, Actor
from tests.auth.helpers import make_init_data, tma

NOW = dt.datetime(2027, 3, 10, 10, 0, tzinfo=UTC)
# Inside the archived season 2026.
OLD = dt.datetime(2026, 5, 5, 12, 0, tzinfo=UTC)
# Telegram ids are long on purpose: a short one could match by chance inside serialised JSON.
ALICE_TG, BOB_TG, CAROL_TG = 7_100_001, 7_100_002, 7_100_003

# Duomo di Milano and spots a few km apart, none of them near the centre of a grid cell.
MILAN = (45.46427, 9.18951)
TURIN = (45.07049, 7.68682)
ROME = (41.89021, 12.49223)


class Member(Actor):
    """An Actor with a Telegram profile that does not repeat its Telegram id."""

    def __init__(self, client, telegram_id: int, user_id: int, name: str) -> None:
        super().__init__(client, telegram_id, user_id)
        self.name = name

    @property
    def profile(self) -> dict[str, object]:
        handle = self.name.lower()
        return {
            "first_name": self.name,
            "username": handle,
            "photo_url": f"https://t.me/i/userpic/320/{handle}.jpg",
        }

    @property
    def headers(self) -> dict[str, str]:
        return tma(make_init_data(user={"id": self.telegram_id, **self.profile}))


def seed(
    db: Session,
    actor_or_id: Actor | int,
    *,
    at: dt.datetime = NOW,
    year: int = 2027,
    location: str = "lavoro",
    point: tuple[float, float] | None = None,
    accuracy: int | None = None,
    note: str | None = None,
    note_private: bool = False,
    tags: tuple[str, ...] = (),
    xp: int = 25,
    deleted: bool = False,
) -> PoopEntry:
    user_id = actor_or_id if isinstance(actor_or_id, int) else actor_or_id.user_id
    lat, lng = point if point else (None, None)
    entry = PoopEntry(
        user_id=user_id,
        season_id=season_by_year(db, year).id,
        occurred_at=at,
        consistency="normale",
        size="media",
        shape="serpente",
        location=location,
        note=note,
        note_private=note_private,
        tags=list(tags),
        lat=lat,
        lng=lng,
        accuracy=accuracy,
        xp_awarded=xp,
        weight_g=180,
    )
    if deleted:
        entry.deleted_at, entry.deleted_by = at, "user"
    db.add(entry)
    db.flush()
    db.refresh(entry)
    return entry


def add_reaction(db: Session, entry: PoopEntry, actor: Actor, emoji: str) -> None:
    db.add(EntryReaction(entry_id=entry.id, user_id=actor.user_id, emoji=emoji))
    db.flush()


def react(actor: Actor, public_id: object, emoji: str, *, remove: bool = False):
    path = f"/feed/{public_id}/reactions/{emoji}"
    send = actor.client.delete if remove else actor.client.put
    return send(path, headers=actor.headers)


def feed(actor: Actor, query: str = ""):
    response = actor.get(f"/feed{query}")
    assert response.status_code == 200, response.text
    return response.json()


def set_member(db: Session, user_id: int, is_member: bool) -> None:
    db.get(AppUser, user_id).is_member = is_member
    db.flush()


def raw(body: object) -> str:
    return json.dumps(body, ensure_ascii=False)


_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def raw_without_uuids(body: object) -> str:
    # Random uuid hex can hold any digit run: numeric needles are checked with ids blanked.
    return _UUID.sub("<uuid>", raw(body))


def keys_of(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys_of(v)}
    if isinstance(value, list):
        return {k for v in value for k in keys_of(v)}
    return set()


def integers_outside(value: object, allowed: set[str]) -> list[tuple[str, int]]:
    found: list[tuple[str, int]] = []

    def walk(node: object, key: str) -> None:
        if isinstance(node, bool):
            return
        if isinstance(node, int) and key not in allowed:
            found.append((key, node))
        elif isinstance(node, dict):
            for k, v in node.items():
                walk(v, k)
        elif isinstance(node, list):
            for v in node:
                walk(v, key)

    walk(value, "")
    return found
