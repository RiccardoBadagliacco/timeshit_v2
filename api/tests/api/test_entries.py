import datetime as dt
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.gamification import compute_xp, load_season_config
from app.models import (
    AchievementDef,
    Outbox,
    PoopEntry,
    Season,
    UserAchievement,
    UserSeasonStats,
)
from app.security.rate_limit import TokenBucketLimiter
from app.services.entries import IdempotencyStore
from app.services.season_catalog import ensure_season_catalog
from tests.api.test_entries_support import (
    BODY,
    UTC,
    Actor,
    Clock,
    add_member,
    build_app,
    shared_session_source,
)
from tests.services.dbsupport import migrated_scratch_db, rolled_back_session

CFG = load_season_config(2027)
ENTRY_XP = compute_xp(CFG, "normale", "media", "lavoro")
ORIGIN_NOW = dt.datetime(2027, 3, 10, 10, 0, tzinfo=UTC)


@pytest.fixture(scope="session")
def entries_engine(engine: Engine) -> Iterator[Engine]:
    with migrated_scratch_db(engine) as eng:
        yield eng


@pytest.fixture
def db(entries_engine: Engine) -> Iterator[Session]:
    with rolled_back_session(entries_engine) as session:
        yield session


@pytest.fixture
def clock() -> Clock:
    return Clock(ORIGIN_NOW)


@pytest.fixture
def api_app(db: Session, clock: Clock):
    return build_app(shared_session_source(db), clock)


@pytest.fixture
def alice(api_app, db: Session) -> Actor:
    return Actor(TestClient(api_app), 1001, add_member(db, 1001))


@pytest.fixture
def bob(api_app, db: Session) -> Actor:
    return Actor(TestClient(api_app), 2002, add_member(db, 2002))


def season_id(db: Session, year: int) -> int:
    return db.scalar(select(Season.id).where(Season.year == year))


def stats_of(db: Session, user_id: int, year: int = 2027) -> UserSeasonStats | None:
    db.expire_all()
    return db.get(UserSeasonStats, (user_id, season_id(db, year)))


def unlock_rows(db: Session, user_id: int, year: int = 2027) -> dict[str, str]:
    db.expire_all()
    rows = db.scalars(
        select(UserAchievement).where(
            UserAchievement.user_id == user_id, UserAchievement.season_id == season_id(db, year)
        )
    )
    return {ua.code: ua.source for ua in rows}


def live_entries(db: Session, user_id: int) -> list[PoopEntry]:
    db.expire_all()
    return list(
        db.scalars(
            select(PoopEntry)
            .where(PoopEntry.user_id == user_id, PoopEntry.deleted_at.is_(None))
            .order_by(PoopEntry.id)
        )
    )


def outbox(db: Session, kind: str | None = None) -> list[Outbox]:
    q = select(Outbox).order_by(Outbox.id)
    if kind:
        q = q.where(Outbox.kind == kind)
    return list(db.scalars(q))


def test_create_returns_entry_xp_unlocks_and_hud(alice, db):
    response = alice.post({**BODY, "shape": "serpente", "tags": ["fretta"], "duration_s": 300})

    assert response.status_code == 201
    data = response.json()
    assert data["xp"] == ENTRY_XP
    assert data["entry"]["xp"] == ENTRY_XP
    assert data["entry"]["season"] == 2027
    assert data["entry"]["occurred_at"].startswith("2027-03-10T10:00:00")
    assert data["entry"]["local_date"] == "2027-03-10"
    assert data["entry"]["weight_g"] == CFG.size["media"].weight_g
    assert data["entry"]["tags"] == ["fretta"]
    first = next(u for u in data["new_unlocks"] if u["code"] == "first")
    assert first["title"] == CFG.achievement("first").title
    assert first["emoji"] == CFG.achievement("first").emoji
    assert data["progress"] == {
        "level": 1,
        "xp_in_level": ENTRY_XP,
        "xp_for_next": 100,
        "season_xp": ENTRY_XP,
        "total": 1,
        "streak_cur": 1,
    }

    stats = stats_of(db, alice.user_id)
    assert (stats.total, stats.xp, stats.streak_cur) == (1, ENTRY_XP, 1)
    assert stats.counts["consistency"] == {"normale": 1}
    assert unlock_rows(db, alice.user_id)["first"] == "engine"


def test_create_reports_level_rank_and_nel_mirino_for_the_result_screen(alice, db):
    data = alice.post().json()
    assert (data["level_up"], data["previous_level"], data["rank_title"]) == (
        False,
        1,
        "Novizio del WC",
    )
    unlocked = {u["code"] for u in data["new_unlocks"]}
    targets = data["targets"]
    assert len(targets) == 3
    for target in targets:
        assert set(target) == {"code", "title", "emoji", "description", "category", "progress"}
        assert set(target["progress"]) == {"current", "target", "label"}
        assert target["code"] not in unlocked
        assert target["progress"]["current"] < target["progress"]["target"]
    assert not {t["code"] for t in targets} & {a.code for a in CFG.achievements if a.hidden}
    assert alice.get("/achievements").json()["targets"] == targets


def test_create_flags_the_level_up_exactly_once(alice, clock):
    first = alice.post().json()
    clock.now += dt.timedelta(hours=1)
    second = alice.post().json()
    clock.now += dt.timedelta(hours=1)
    third = alice.post().json()
    steps = [
        (d["level_up"], d["previous_level"], d["progress"]["level"])
        for d in (first, second, third)
    ]
    assert steps == [(False, 1, 1), (True, 1, 2), (False, 2, 2)]


def test_create_reports_the_new_rank_when_the_ladder_is_climbed(alice, clock):
    seen = []
    for _ in range(7):
        clock.now += dt.timedelta(hours=1)
        data = alice.post().json()
        seen.append((data["progress"]["level"], data["rank_title"], data["level_up"]))
    assert seen[5] == (4, "Novizio del WC", False)
    assert seen[6] == (5, "Apprendista Scarico", True)


def test_replayed_idempotent_post_returns_the_same_result_screen(alice):
    key = str(uuid.uuid4())
    first = alice.post(key=key).json()
    assert alice.post(key=key).json() == first


def test_delete_recomputes_stats_and_revokes_engine_unlock(alice, db, clock):
    entry_id = alice.post().json()["entry"]["id"]
    assert "first" in unlock_rows(db, alice.user_id)

    clock.now += dt.timedelta(minutes=5)
    response = alice.delete(entry_id)

    assert response.status_code == 204
    assert response.content == b""
    stats = stats_of(db, alice.user_id)
    assert (stats.total, stats.xp, stats.streak_cur) == (0, 0, 0)
    assert "first" not in unlock_rows(db, alice.user_id)
    row = db.get(PoopEntry, entry_id)
    assert row.deleted_by == "user"
    assert row.deleted_at == clock.now
    assert live_entries(db, alice.user_id) == []


def test_delete_one_of_two_keeps_remaining_totals(alice, db, clock):
    first = alice.post().json()["entry"]["id"]
    clock.now += dt.timedelta(hours=1)
    alice.post()
    assert alice.delete(first).status_code == 204
    stats = stats_of(db, alice.user_id)
    assert (stats.total, stats.xp) == (1, ENTRY_XP)
    assert "first" in unlock_rows(db, alice.user_id)


def test_legacy_unlock_is_never_revoked_nor_reissued(alice, db, clock):
    ensure_season_catalog(db, db.get(Season, season_id(db, 2027)))
    db.add(
        UserAchievement(
            user_id=alice.user_id, season_id=season_id(db, 2027), code="first", source="legacy"
        )
    )
    db.flush()

    created = alice.post().json()
    assert "first" not in {u["code"] for u in created["new_unlocks"]}
    assert unlock_rows(db, alice.user_id)["first"] == "legacy"

    clock.now += dt.timedelta(minutes=1)
    assert alice.delete(created["entry"]["id"]).status_code == 204
    assert unlock_rows(db, alice.user_id)["first"] == "legacy"
    assert not [o for o in outbox(db, "achievement_unlocked") if o.payload["code"] == "first"]


def test_delete_in_archived_season_is_409(alice, db, clock):
    clock.now = dt.datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
    entry_id = alice.post().json()["entry"]["id"]
    before = stats_of(db, alice.user_id, 2026)
    outbox_before = len(outbox(db))

    clock.now = dt.datetime(2027, 1, 10, 12, 0, tzinfo=UTC)
    response = alice.delete(entry_id)

    assert response.status_code == 409
    assert response.json() == {"detail": "season_archived"}
    assert db.get(PoopEntry, entry_id).deleted_at is None
    assert stats_of(db, alice.user_id, 2026).total == before.total == 1
    assert len(outbox(db)) == outbox_before


def test_year_boundary_follows_rome_time(alice, clock):
    clock.now = dt.datetime(2026, 12, 31, 22, 59, tzinfo=UTC)
    before = alice.post().json()["entry"]
    clock.now = dt.datetime(2026, 12, 31, 23, 0, tzinfo=UTC)
    after = alice.post().json()["entry"]
    assert (before["season"], before["local_date"]) == (2026, "2026-12-31")
    assert (after["season"], after["local_date"]) == (2027, "2027-01-01")


def test_no_season_covering_now_is_409(alice, db, clock):
    clock.now = dt.datetime(2030, 6, 1, tzinfo=UTC)
    response = alice.post()
    assert response.status_code == 409
    assert response.json() == {"detail": "season_closed"}
    assert live_entries(db, alice.user_id) == []
    assert outbox(db) == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("consistency", "pellets"),
        ("size", "XXL"),
        ("shape", "triangolo"),
        ("location", "luna"),
    ],
)
def test_unknown_codes_are_422_and_nothing_is_written(alice, db, field, value):
    response = alice.post({**BODY, field: value})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]
    assert live_entries(db, alice.user_id) == []
    assert outbox(db) == []
    assert stats_of(db, alice.user_id) is None


def test_every_invalid_field_is_reported(alice):
    response = alice.post({"consistency": "x", "size": "y", "location": "z"})
    fields = {d["loc"][1] for d in response.json()["detail"]}
    assert fields == {"consistency", "size", "location"}


def test_home_coordinates_are_stored_when_the_user_attaches_them(alice, db):
    response = alice.post({**BODY, "location": "casa", "lat": 45.4642, "lng": 9.19, "accuracy": 12})
    assert response.status_code == 201
    entry = response.json()["entry"]
    assert (entry["lat"], entry["lng"], entry["accuracy"]) == (45.4642, 9.19, 12)
    (row,) = live_entries(db, alice.user_id)
    assert (row.lat, row.lng, row.accuracy) == (45.4642, 9.19, 12)


def test_non_home_coordinates_are_stored_and_returned_to_owner(alice, db):
    response = alice.post({**BODY, "lat": 45.4642, "lng": 9.19, "accuracy": 12})
    entry = response.json()["entry"]
    assert (entry["lat"], entry["lng"], entry["accuracy"]) == (45.4642, 9.19, 12)
    (row,) = live_entries(db, alice.user_id)
    assert (row.lat, row.lng, row.accuracy) == (45.4642, 9.19, 12)


def test_outbox_never_carries_coordinates(alice, db):
    alice.post({**BODY, "lat": 45.4642, "lng": 9.19, "accuracy": 12, "note": "vista lago"})
    alice.post({**BODY, "location": "casa", "lat": 45.1, "lng": 9.2})
    rows = outbox(db)
    assert rows
    blob = " ".join(str(r.payload) for r in rows)
    for needle in ("45.4642", "9.19", "45.1", "9.2"):
        assert needle not in blob
    for row in rows:
        assert not {"lat", "lng", "accuracy", "latitude", "longitude"} & set(row.payload)


def test_outbox_entry_created_payload_and_note_rules(alice, db):
    public = alice.post({**BODY, "note": "ottima giornata"}).json()["entry"]
    private = alice.post({**BODY, "note": "segreto di stato", "note_private": True}).json()["entry"]

    created = {o.payload["entry_id"]: o.payload for o in outbox(db, "entry_created")}
    assert created[public["id"]] == {
        "entry_id": public["id"],
        "user_id": alice.user_id,
        "season_year": 2027,
        "xp": ENTRY_XP,
        "consistency": "normale",
        "size": "media",
        "shape": None,
        "location": "lavoro",
        "note": "ottima giornata",
        "occurred_at": ORIGIN_NOW.isoformat(),
    }
    assert "note" not in created[private["id"]]
    assert "segreto di stato" not in " ".join(str(o.payload) for o in outbox(db))
    assert private["note"] == "segreto di stato"
    assert private["note_private"] is True


def test_outbox_has_one_achievement_unlocked_per_new_unlock(alice, db):
    created = alice.post().json()
    events = outbox(db, "achievement_unlocked")
    assert {e.payload["code"] for e in events} == {u["code"] for u in created["new_unlocks"]}
    assert len(events) == len(created["new_unlocks"])
    for e in events:
        assert e.payload["user_id"] == alice.user_id
        assert e.payload["season_year"] == 2027
        assert e.payload["entry_id"] == created["entry"]["id"]

    again = alice.post().json()
    assert not {u["code"] for u in again["new_unlocks"]} & {
        u["code"] for u in created["new_unlocks"]
    }


def test_delete_enqueues_entry_deleted_without_extras(alice, db):
    entry_id = alice.post().json()["entry"]["id"]
    alice.delete(entry_id)
    (event,) = outbox(db, "entry_deleted")
    assert event.payload == {"entry_id": entry_id, "user_id": alice.user_id}


def test_delete_of_other_users_entry_is_404_and_changes_nothing(alice, bob, db):
    theirs = bob.post().json()["entry"]["id"]
    before = len(outbox(db))

    response = alice.delete(theirs)

    assert response.status_code == 404
    assert response.json() == {"detail": "entry_not_found"}
    assert db.get(PoopEntry, theirs).deleted_at is None
    assert stats_of(db, bob.user_id).total == 1
    assert len(outbox(db)) == before


def test_delete_unknown_or_already_deleted_is_404(alice):
    assert alice.delete(987654321).status_code == 404
    entry_id = alice.post().json()["entry"]["id"]
    assert alice.delete(entry_id).status_code == 204
    assert alice.delete(entry_id).status_code == 404


@pytest.mark.parametrize("bad", ["abc", "0", "-1", str(2**63)])
def test_delete_rejects_malformed_ids(alice, bad):
    assert alice.delete(bad).status_code == 422


def test_users_only_see_their_own_entries(alice, bob, clock):
    mine = alice.post({**BODY, "lat": 45.5, "lng": 9.5}).json()["entry"]["id"]
    clock.now += dt.timedelta(minutes=1)
    theirs = bob.post({**BODY, "lat": 41.9, "lng": 12.5}).json()["entry"]["id"]

    alice_list = alice.get("/entries?season=2027&month=3").json()
    bob_list = bob.get("/entries?season=2027&month=3").json()

    assert [e["id"] for e in alice_list["entries"]] == [mine]
    assert [e["id"] for e in bob_list["entries"]] == [theirs]
    assert alice_list["entries"][0]["lat"] == 45.5
    assert str(theirs) not in alice.get("/entries/last").text
    assert alice.get("/entries/last").json()["id"] == mine
    assert bob.get("/entries/last").json()["id"] == theirs
    assert alice.get("/entries/days?month=3").json()["kpi"]["total"] == 1


def test_client_supplied_time_user_and_xp_are_ignored(alice, bob, db):
    response = alice.post(
        {
            **BODY,
            "occurred_at": "2020-01-01T00:00:00Z",
            "user_id": bob.user_id,
            "xp_awarded": 9999,
            "xp": 9999,
            "weight_g": 1,
            "season_id": 1,
            "deleted_at": "2020-01-01T00:00:00Z",
        }
    )
    assert response.status_code == 201
    (row,) = live_entries(db, alice.user_id)
    assert row.occurred_at == ORIGIN_NOW
    assert row.xp_awarded == ENTRY_XP
    assert row.weight_g == CFG.size["media"].weight_g
    assert live_entries(db, bob.user_id) == []


@pytest.mark.parametrize(
    "patch",
    [
        {"note": "x" * 281},
        {"tags": ["a", "b", "c", "d", "e", "f"]},
        {"tags": ["x" * 25]},
        {"tags": [""]},
        {"tags": ["Spicy!"]},
        {"tags": ["con spazio"]},
        {"duration_s": 3601},
        {"duration_s": -1},
        {"lat": 45.0},
        {"lng": 9.0},
        {"lat": 91, "lng": 9},
        {"lat": 45, "lng": 181},
        {"lat": -91, "lng": 9},
        {"accuracy": 5},
        {"lat": 45, "lng": 9, "accuracy": -1},
        {"note_private": "forse"},
        {"consistency": ""},
        {"size": "x" * 33},
    ],
)
def test_invalid_bodies_are_422_without_side_effects(alice, db, patch):
    response = alice.post({**BODY, **patch})
    assert response.status_code == 422
    assert live_entries(db, alice.user_id) == []
    assert outbox(db) == []


def test_boundary_values_are_accepted(alice):
    response = alice.post(
        {
            **BODY,
            "note": "n" * 280,
            "tags": ["a-1", "b_2", "c", "d", "x" * 24],
            "duration_s": 3600,
            "lat": -90,
            "lng": 180,
            "accuracy": 0,
        }
    )
    assert response.status_code == 201


def test_duplicate_tags_are_collapsed_and_blank_note_dropped(alice):
    entry = alice.post({**BODY, "tags": ["a", "a", "b"], "note": "   "}).json()["entry"]
    assert entry["tags"] == ["a", "b"]
    assert entry["note"] is None


def test_requires_authentication(api_app):
    anonymous = TestClient(api_app)
    assert anonymous.post("/entries", json=BODY).status_code == 401
    assert anonymous.delete("/entries/1").status_code == 401
    assert anonymous.get("/entries").status_code == 401
    assert anonymous.get("/entries/last").status_code == 401
    assert anonymous.get("/entries/days").status_code == 401


def test_idempotency_key_returns_same_response_without_second_write(alice, db):
    key = str(uuid.uuid4())
    first = alice.post(key=key)
    second = alice.post(key=key)

    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()
    assert len(live_entries(db, alice.user_id)) == 1
    assert len(outbox(db, "entry_created")) == 1
    assert stats_of(db, alice.user_id).total == 1


def test_different_keys_or_no_key_create_distinct_entries(alice, db):
    alice.post(key=str(uuid.uuid4()))
    alice.post(key=str(uuid.uuid4()))
    alice.post()
    assert len(live_entries(db, alice.user_id)) == 3


def test_idempotency_keys_are_scoped_per_user(alice, bob, db):
    key = str(uuid.uuid4())
    a = alice.post(key=key).json()
    b = bob.post(key=key).json()
    assert a["entry"]["id"] != b["entry"]["id"]
    assert len(live_entries(db, bob.user_id)) == 1


def test_idempotency_key_reused_with_another_body_is_422(alice, db):
    key = str(uuid.uuid4())
    assert alice.post(key=key).status_code == 201
    response = alice.post({**BODY, "size": "grande"}, key=key)
    assert response.status_code == 422
    assert response.json() == {"detail": "idempotency_key_reused"}
    assert len(live_entries(db, alice.user_id)) == 1


def test_failed_request_does_not_consume_the_idempotency_key(alice, db, clock):
    key = str(uuid.uuid4())
    clock.now = dt.datetime(2030, 6, 1, tzinfo=UTC)
    assert alice.post(key=key).status_code == 409
    clock.now = ORIGIN_NOW
    assert alice.post(key=key).status_code == 201
    assert len(live_entries(db, alice.user_id)) == 1


def test_idempotency_key_must_be_a_uuid(alice, db):
    assert alice.post(key="not-a-uuid").status_code == 422
    assert live_entries(db, alice.user_id) == []


def test_idempotency_entry_expires_after_ten_minutes(alice, db, api_app):
    ticks = {"t": 1000.0}
    api_app.state.entries_idempotency = IdempotencyStore(ttl_s=600, clock=lambda: ticks["t"])
    key = str(uuid.uuid4())
    alice.post(key=key)
    ticks["t"] += 599
    alice.post(key=key)
    assert len(live_entries(db, alice.user_id)) == 1
    ticks["t"] += 2
    alice.post(key=key)
    assert len(live_entries(db, alice.user_id)) == 2


def test_write_endpoints_are_rate_limited(api_app, alice):
    api_app.state.write_limiter = TokenBucketLimiter(capacity=2, per_seconds=3600)
    entry_id = alice.post().json()["entry"]["id"]
    assert alice.delete(entry_id).status_code == 204
    limited = alice.delete(entry_id)
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) >= 1
    assert alice.post().status_code == 429
    assert alice.get("/entries/last").status_code in (200, 404)


def test_first_post_creates_the_2027_catalog(alice, db):
    sid = season_id(db, 2027)
    assert (
        db.scalar(
            select(func.count()).select_from(AchievementDef).where(AchievementDef.season_id == sid)
        )
        == 0
    )
    assert db.get(Season, sid).config == {}

    assert alice.post().status_code == 201

    db.expire_all()
    expected = len(CFG.achievements)
    assert (
        db.scalar(
            select(func.count()).select_from(AchievementDef).where(AchievementDef.season_id == sid)
        )
        == expected
    )
    assert db.get(Season, sid).config["year"] == 2027
    codes = set(db.scalars(select(AchievementDef.code).where(AchievementDef.season_id == sid)))
    assert codes == {a.code for a in CFG.achievements}

    alice.post()
    assert (
        db.scalar(
            select(func.count()).select_from(AchievementDef).where(AchievementDef.season_id == sid)
        )
        == expected
    )


def test_list_defaults_to_current_season_and_month(alice, clock):
    alice.post()
    clock.now = dt.datetime(2027, 4, 2, 8, 0, tzinfo=UTC)
    alice.post()

    default = alice.get("/entries").json()
    assert (default["season"], default["month"]) == (2027, 4)
    assert len(default["entries"]) == 1
    march = alice.get("/entries?month=3").json()
    assert (march["season"], march["month"]) == (2027, 3)
    assert len(march["entries"]) == 1
    assert alice.get("/entries?month=5").json()["entries"] == []


def test_list_is_newest_first_and_excludes_deleted(alice, clock):
    ids = []
    for _ in range(3):
        ids.append(alice.post().json()["entry"]["id"])
        clock.now += dt.timedelta(hours=1)
    alice.delete(ids[1])
    listed = alice.get("/entries?season=2027&month=3").json()["entries"]
    assert [e["id"] for e in listed] == [ids[2], ids[0]]


def test_list_of_archived_season(alice, clock):
    clock.now = dt.datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
    alice.post()
    clock.now = dt.datetime(2027, 3, 10, 10, 0, tzinfo=UTC)
    past = alice.get("/entries?season=2026&month=11").json()
    assert (past["season"], len(past["entries"])) == (2026, 1)
    assert past["entries"][0]["season"] == 2026
    assert alice.get("/entries?season=2027&month=11").json()["entries"] == []


def test_list_month_uses_rome_local_date(alice, clock):
    clock.now = dt.datetime(2027, 3, 31, 23, 30, tzinfo=UTC)
    entry = alice.post().json()["entry"]
    assert entry["local_date"] == "2027-04-01"
    assert alice.get("/entries?month=3").json()["entries"] == []
    assert len(alice.get("/entries?month=4").json()["entries"]) == 1


@pytest.mark.parametrize("query", ["month=0", "month=13", "month=x", "season=1", "season=abc"])
def test_list_rejects_bad_query(alice, query):
    assert alice.get(f"/entries?{query}").status_code == 422
    assert alice.get(f"/entries/days?{query}").status_code == 422


def test_list_unknown_season_is_404(alice):
    assert alice.get("/entries?season=2099").status_code == 404
    assert alice.get("/entries/days?season=2099").status_code == 404


def test_list_without_current_season_is_404(alice, clock):
    clock.now = dt.datetime(2030, 6, 1, tzinfo=UTC)
    assert alice.get("/entries").status_code == 404
    assert alice.get("/entries/last").status_code == 404


def test_last_returns_latest_live_entry_of_current_season(alice, clock):
    assert alice.get("/entries/last").status_code == 404
    alice.post({**BODY, "size": "piccola"})
    clock.now += dt.timedelta(hours=2)
    newest = alice.post({**BODY, "size": "boss", "shape": "palline"}).json()["entry"]["id"]
    last = alice.get("/entries/last").json()
    assert (last["id"], last["size"], last["shape"]) == (newest, "boss", "palline")

    alice.delete(newest)
    assert alice.get("/entries/last").json()["size"] == "piccola"


def test_last_ignores_previous_seasons(alice, clock):
    clock.now = dt.datetime(2026, 12, 20, 9, 0, tzinfo=UTC)
    alice.post()
    clock.now = dt.datetime(2027, 1, 5, 9, 0, tzinfo=UTC)
    assert alice.get("/entries/last").status_code == 404


def test_days_counts_per_local_day_with_kpi(alice, clock):
    for at in (
        dt.datetime(2027, 3, 10, 7, 0, tzinfo=UTC),
        dt.datetime(2027, 3, 10, 12, 0, tzinfo=UTC),
        dt.datetime(2027, 3, 10, 18, 0, tzinfo=UTC),
        dt.datetime(2027, 3, 12, 9, 0, tzinfo=UTC),
        dt.datetime(2027, 3, 12, 23, 30, tzinfo=UTC),
        dt.datetime(2027, 4, 1, 9, 0, tzinfo=UTC),
    ):
        clock.now = at
        alice.post()
    clock.now = ORIGIN_NOW

    march = alice.get("/entries/days?season=2027&month=3").json()
    assert march["days"] == [
        {"date": "2027-03-10", "count": 3},
        {"date": "2027-03-12", "count": 1},
        {"date": "2027-03-13", "count": 1},
    ]
    assert march["kpi"] == {"total": 5, "active_days": 3, "max_in_day": 3}
    assert (march["season"], march["month"]) == (2027, 3)

    assert alice.get("/entries/days").json()["kpi"]["total"] == 5
    assert alice.get("/entries/days?month=4").json()["kpi"] == {
        "total": 1,
        "active_days": 1,
        "max_in_day": 1,
    }
    assert alice.get("/entries/days?month=6").json() == {
        "season": 2027,
        "month": 6,
        "days": [],
        "kpi": {"total": 0, "active_days": 0, "max_in_day": 0},
    }


def test_days_exclude_deleted_entries(alice, clock):
    a = alice.post().json()["entry"]["id"]
    clock.now += dt.timedelta(hours=1)
    alice.post()
    alice.delete(a)
    kpi = alice.get("/entries/days?month=3").json()["kpi"]
    assert kpi == {"total": 1, "active_days": 1, "max_in_day": 1}


@pytest.mark.parametrize("text", ["a\x00b", "a\x07b", "two\nlines", "a​b", "a‮b", "﻿x", "a⁧b"])
def test_note_with_control_or_invisible_characters_is_422(alice, db, text):
    response = alice.post({**BODY, "note": text})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "note"]
    assert live_entries(db, alice.user_id) == []
    assert outbox(db) == []


def test_tag_with_invisible_character_is_422(alice, db):
    response = alice.post({**BODY, "tags": ["fre​tta"]})
    assert response.status_code == 422
    assert live_entries(db, alice.user_id) == []


def _unlock_events(db: Session, user_id: int, code: str | None = None) -> list[Outbox]:
    return [
        o
        for o in outbox(db, "achievement_unlocked")
        if o.payload["user_id"] == user_id and (code is None or o.payload["code"] == code)
    ]


def test_delete_and_recreate_does_not_renotify_the_same_unlock(alice, db, clock):
    created = alice.post().json()
    assert "first" in {u["code"] for u in created["new_unlocks"]}
    queued = [o.payload["code"] for o in _unlock_events(db, alice.user_id)]

    clock.now += dt.timedelta(minutes=1)
    assert alice.delete(created["entry"]["id"]).status_code == 204
    assert "first" not in unlock_rows(db, alice.user_id)
    clock.now += dt.timedelta(minutes=1)
    again = alice.post().json()

    assert "first" in {u["code"] for u in again["new_unlocks"]}
    assert [o.payload["code"] for o in _unlock_events(db, alice.user_id)] == queued
    assert len(_unlock_events(db, alice.user_id, "first")) == 1


def test_unlock_dedup_is_per_user(alice, bob, db, clock):
    alice.post()
    clock.now += dt.timedelta(minutes=1)
    bob.post()

    assert len(_unlock_events(db, alice.user_id, "first")) == 1
    assert len(_unlock_events(db, bob.user_id, "first")) == 1


def test_unlock_dedup_is_per_season(alice, db, clock):
    clock.now = dt.datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
    alice.post()
    clock.now = dt.datetime(2027, 1, 10, 12, 0, tzinfo=UTC)
    alice.post()

    first = _unlock_events(db, alice.user_id, "first")
    assert sorted(o.payload["season_year"] for o in first) == [2026, 2027]


def test_dedup_looks_at_sent_events_too(alice, db, clock):
    created = alice.post().json()
    for event in _unlock_events(db, alice.user_id):
        event.sent_at = clock.now
    db.flush()
    clock.now += dt.timedelta(minutes=1)
    alice.delete(created["entry"]["id"])
    clock.now += dt.timedelta(minutes=1)
    alice.post()

    assert len(_unlock_events(db, alice.user_id, "first")) == 1


def test_note_accepts_composed_emoji_but_rejects_bidi():
    from pydantic import ValidationError

    from app.schemas.entries import EntryCreate

    base = {"consistency": "normale", "size": "media", "location": "casa"}
    family = "\U0001F468‍\U0001F469‍\U0001F467"
    assert EntryCreate(**base, note=f"famiglia {family}").note.endswith(family)
    for bad in ("‮", "​", "⁦"):
        try:
            EntryCreate(**base, note=f"x{bad}y")
        except ValidationError:
            continue
        raise AssertionError(f"accepted {bad!r}")
