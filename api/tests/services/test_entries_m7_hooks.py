import datetime as dt

from sqlalchemy import select

from app.models import AppUser, UserSeasonStats
from app.schemas.entries import EntryCreate
from app.services import entries as svc

NOW = dt.datetime(2027, 3, 10, 10, 0, tzinfo=dt.UTC)
BODY = EntryCreate(consistency="normale", size="media", location="casa", lat=45.46, lng=9.19)


def _user(session) -> int:
    user = AppUser(telegram_id=777, is_member=True)
    session.add(user)
    session.flush()
    return user.id


def test_place_and_overtake_hooks_run_in_order(svc_session, monkeypatch):
    user_id = _user(svc_session)
    calls: list[tuple] = []

    def place(session, entry):
        calls.append(("place", entry.id, entry.lat, entry.lng))

    def overtakes(session, entry, now):
        stats = session.scalars(
            select(UserSeasonStats).where(UserSeasonStats.user_id == user_id)
        ).one()
        calls.append(("overtakes", entry.id, stats.total, now))

    monkeypatch.setattr(svc, "resolve_place", place)
    monkeypatch.setattr(svc, "enqueue_overtakes", overtakes)

    created = svc.create_entry(svc_session, user_id, BODY, NOW)

    assert calls == [
        ("place", None, 45.46, 9.19),
        ("overtakes", created.entry.id, 1, NOW),
    ]


def test_hooks_leave_the_entry_unresolved_while_geo_city_is_empty(svc_session):
    created = svc.create_entry(svc_session, _user(svc_session), BODY, NOW)
    entry = created.entry
    assert (entry.city_id, entry.country_code, entry.geo_resolved_at) == (None, None, None)
