from datetime import UTC, datetime

import pytest

from app.gamification import load_season_config
from app.models import Season
from tests.api.conftest import JAN_2_2027

TOP_KEYS = {
    "season",
    "timezone",
    "base_xp",
    "default_weight_g",
    "water_goal_ml",
    "consistency",
    "size",
    "shape",
    "location",
    "bucket",
    "level_curve",
}


def test_default_is_current_season_with_exact_shape(client, auth):
    response = client.get("/config", headers=auth())
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert set(body) == TOP_KEYS
    assert body["season"] == 2026
    assert body["timezone"] == "Europe/Rome"
    assert body["water_goal_ml"] == 2000
    assert body["level_curve"] == {"kind": "linear", "xp_per_level": 100}
    assert body["consistency"][0] == {"code": "dura", "label": "Dura", "emoji": "🪨", "xp": 15}
    assert body["size"][-1] == {
        "code": "boss",
        "label": "Boss",
        "emoji": "🟤",
        "xp": 50,
        "weight_g": 350,
    }
    assert set(body["bucket"]) == {"target_kg", "milestones"}
    assert body["bucket"]["milestones"][0] == {"kg": 5, "label": "gatto", "emoji": "🐱"}
    assert body["bucket"]["milestones"][-1] == {"kg": 1000, "label": "balena", "emoji": "🐋"}


@pytest.mark.parametrize("year", [2026, 2027])
def test_payload_mirrors_season_config(client, auth, year):
    body = client.get(f"/config?season={year}", headers=auth()).json()
    cfg = load_season_config(year)
    assert body["season"] == year
    assert body["base_xp"] == cfg.base_xp
    assert body["default_weight_g"] == cfg.default_weight_g
    for dim in ("consistency", "size", "shape", "location"):
        source = getattr(cfg, dim)
        assert [c["code"] for c in body[dim]] == list(source)
        for item in body[dim]:
            cat = source[item["code"]]
            assert (item["label"], item["emoji"], item["xp"]) == (cat.label, cat.emoji, cat.xp)
    assert all(
        c["weight_g"] == cfg.size[c["code"]].weight_g and set(c) >= {"code", "weight_g"}
        for c in body["size"]
    )
    assert body["bucket"]["target_kg"] == cfg.bucket.target_kg
    assert [m["label"] for m in body["bucket"]["milestones"]] == [
        m.label for m in cfg.bucket.milestones
    ]
    assert not any(set(c) - {"code", "label", "emoji", "xp"} for c in body["shape"])


def test_default_follows_the_date(client, auth, clock):
    clock.now = JAN_2_2027
    assert client.get("/config", headers=auth()).json()["season"] == 2027
    assert client.get("/config?season=2026", headers=auth()).json()["season"] == 2026


def test_same_for_every_user_and_free_of_user_data(client, auth, make_user, add_stats):
    alice = make_user(1001, first_name="Alice")
    add_stats(alice, total=99, xp=999)
    a = client.get("/config", headers=auth(1001, first_name="Alice", username="alice"))
    b = client.get("/config", headers=auth(1002, first_name="Bob", username="bob"))
    assert a.json() == b.json()
    assert not {"alice", "bob", "1001", "1002"} & set(a.text.lower().replace('"', " ").split())


def test_unknown_season_is_404(client, auth):
    response = client.get("/config?season=2025", headers=auth())
    assert (response.status_code, response.json()) == (404, {"detail": "season_not_found"})


def test_no_season_covers_today_is_404(client, auth, clock):
    clock.now = datetime(2030, 6, 1, tzinfo=UTC)
    assert client.get("/config", headers=auth()).status_code == 404


def test_season_without_config_file_is_404_not_500(client, auth, migrated_session):
    migrated_session.add(
        Season(
            year=2028,
            starts_at=datetime(2027, 12, 31, 23, tzinfo=UTC),
            ends_at=datetime(2028, 12, 31, 23, tzinfo=UTC),
            status="archived",
        )
    )
    migrated_session.flush()
    response = client.get("/config?season=2028", headers=auth())
    assert (response.status_code, response.json()) == (404, {"detail": "season_not_found"})


@pytest.mark.parametrize("value", ["1999", "2101", "x", ""])
def test_season_out_of_range_or_malformed_is_422(client, auth, value):
    assert client.get(f"/config?season={value}", headers=auth()).status_code == 422


def test_requires_auth(client):
    for url in ("/config", "/config?season=1", "/config?season=2026"):
        response = client.get(url)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "tma"
