import importlib.util
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, delete, insert, inspect, select
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.models import (
    AppUser,
    ChallengeMember,
    ChallengeWeek,
    GeoCity,
    PoopEntry,
    ReminderLog,
    ReminderPref,
    Season,
)

NOW = datetime(2027, 3, 1, 8, 30, tzinfo=UTC)

M7_TABLES = {
    "geo_city",
    "reminder_pref",
    "reminder_log",
    "challenge_week",
    "challenge_member",
}
ENTRY_PLACE_COLUMNS = {"city_id", "country_code", "geo_resolved_at"}


def _fks(insp, table: str) -> dict[str, str | None]:
    return {
        fk["referred_table"]: fk["options"].get("ondelete") for fk in insp.get_foreign_keys(table)
    }


def _check_names(insp, table: str) -> set[str]:
    return {c["name"] for c in insp.get_check_constraints(table)}


def test_geo_migration_0008_roundtrip(scratch_db):
    url, cfg = scratch_db
    eng = create_engine(url)
    try:
        command.upgrade(cfg, "0007")
        with eng.connect() as conn:
            insp = inspect(conn)
            assert "geo_city" not in insp.get_table_names()
            assert not ENTRY_PLACE_COLUMNS & {c["name"] for c in insp.get_columns("poop_entry")}

        command.upgrade(cfg, "0008")
        with eng.connect() as conn:
            insp = inspect(conn)
            assert insp.get_pk_constraint("geo_city")["constrained_columns"] == ["geoname_id"]
            columns = {c["name"]: c for c in insp.get_columns("geo_city")}
            assert list(columns) == [
                "geoname_id",
                "name",
                "name_it",
                "country_code",
                "lat",
                "lng",
                "population",
            ]
            assert {n for n, c in columns.items() if c["nullable"]} == {"name_it"}
            index = {i["name"]: i for i in insp.get_indexes("geo_city")}["ix_geo_city_lat_lng"]
            assert index["column_names"] == ["lat", "lng"]
            entry_columns = {c["name"]: c for c in insp.get_columns("poop_entry")}
            assert all(entry_columns[c]["nullable"] for c in ENTRY_PLACE_COLUMNS)
            assert _fks(insp, "poop_entry")["geo_city"] == "SET NULL"
            place = {i["name"]: i for i in insp.get_indexes("poop_entry")}["ix_poop_entry_city_id"]
            assert place["column_names"] == ["city_id"]
            assert "city_id IS NOT NULL" in place["dialect_options"]["postgresql_where"]

        command.downgrade(cfg, "0007")
        with eng.connect() as conn:
            insp = inspect(conn)
            assert "geo_city" not in insp.get_table_names()
            assert not ENTRY_PLACE_COLUMNS & {c["name"] for c in insp.get_columns("poop_entry")}
            assert "geo_city" not in _fks(insp, "poop_entry")
            indexes = {i["name"] for i in insp.get_indexes("poop_entry")}
            assert "ix_poop_entry_city_id" not in indexes

        command.upgrade(cfg, "head")
        command.check(cfg)
    finally:
        eng.dispose()


def test_reminders_migration_0009_roundtrip(scratch_db):
    url, cfg = scratch_db
    eng = create_engine(url)
    try:
        command.upgrade(cfg, "0008")
        with eng.connect() as conn:
            assert not {"reminder_pref", "reminder_log"} & set(inspect(conn).get_table_names())

        command.upgrade(cfg, "0009")
        with eng.connect() as conn:
            insp = inspect(conn)
            assert insp.get_pk_constraint("reminder_pref")["constrained_columns"] == ["user_id"]
            assert insp.get_pk_constraint("reminder_log")["constrained_columns"] == [
                "user_id",
                "kind",
                "slot",
            ]
            assert _fks(insp, "reminder_pref") == {"app_user": "CASCADE"}
            assert _fks(insp, "reminder_log") == {"app_user": "CASCADE"}
            assert _check_names(insp, "reminder_log") == {"ck_reminder_log_kind_values"}

        command.downgrade(cfg, "0008")
        with eng.connect() as conn:
            assert not {"reminder_pref", "reminder_log"} & set(inspect(conn).get_table_names())

        command.upgrade(cfg, "head")
        command.check(cfg)
    finally:
        eng.dispose()


def test_challenge_migration_0010_roundtrip(scratch_db):
    url, cfg = scratch_db
    eng = create_engine(url)
    try:
        command.upgrade(cfg, "0009")
        with eng.connect() as conn:
            assert not {"challenge_week", "challenge_member"} & set(inspect(conn).get_table_names())

        command.upgrade(cfg, "0010")
        with eng.connect() as conn:
            insp = inspect(conn)
            assert insp.get_pk_constraint("challenge_week")["constrained_columns"] == ["id"]
            assert insp.get_pk_constraint("challenge_member")["constrained_columns"] == [
                "week_id",
                "user_id",
            ]
            uniques = insp.get_unique_constraints("challenge_week")
            assert [(u["name"], u["column_names"]) for u in uniques] == [
                ("uq_challenge_week_season_id_week_start", ["season_id", "week_start"])
            ]
            assert _check_names(insp, "challenge_week") == {
                "ck_challenge_week_week_end_after_start"
            }
            assert _check_names(insp, "challenge_member") == {"ck_challenge_member_team_values"}
            assert _fks(insp, "challenge_week") == {"season": "RESTRICT"}
            assert _fks(insp, "challenge_member") == {
                "challenge_week": "CASCADE",
                "app_user": "RESTRICT",
            }

        command.downgrade(cfg, "0009")
        with eng.connect() as conn:
            assert not {"challenge_week", "challenge_member"} & set(inspect(conn).get_table_names())

        command.upgrade(cfg, "head")
        command.check(cfg)
    finally:
        eng.dispose()


def test_reminder_kinds_come_from_one_place_and_the_migration_literal_matches():
    from app.models.reminder import REMINDER_KINDS
    from app.services import reminder_rules as rules

    path = Path(__file__).parents[2] / "alembic" / "versions" / "0009_reminders.py"
    spec = importlib.util.spec_from_file_location("migration_0009", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    assert migration.KINDS == REMINDER_KINDS
    assert set(REMINDER_KINDS) == {
        rules.GOLDEN_HOUR,
        rules.WATER,
        rules.OVERTAKE,
        rules.OVERTAKE_CLOSE,
        rules.SUNDAY_BULLETIN,
    }


def test_head_has_every_m7_table(migrated_engine):
    with migrated_engine.connect() as conn:
        assert M7_TABLES <= set(inspect(conn).get_table_names())


def _season(session) -> Season:
    return session.scalars(select(Season).where(Season.year == 2027)).one()


def _user(session, telegram_id=1) -> AppUser:
    user = AppUser(telegram_id=telegram_id)
    session.add(user)
    session.flush()
    return user


def _expect_integrity_error(session, *objs):
    session.add_all(objs)
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def _city(geoname_id=3173435, **kw) -> GeoCity:
    data = dict(
        geoname_id=geoname_id,
        name="Milan",
        name_it="Milano",
        country_code="IT",
        lat=45.46427,
        lng=9.18951,
        population=1371498,
    )
    data.update(kw)
    return GeoCity(**data)


def test_deleting_a_city_clears_it_from_entries(migrated_session):
    user = _user(migrated_session)
    migrated_session.add(_city())
    migrated_session.flush()
    entry = PoopEntry(
        user_id=user.id,
        season_id=_season(migrated_session).id,
        occurred_at=NOW,
        consistency="normale",
        size="media",
        location="casa",
        xp_awarded=10,
        weight_g=200,
        city_id=3173435,
        country_code="IT",
        geo_resolved_at=NOW,
    )
    migrated_session.add(entry)
    migrated_session.flush()

    migrated_session.execute(delete(GeoCity).where(GeoCity.geoname_id == 3173435))
    migrated_session.refresh(entry)

    assert entry.city_id is None
    assert (entry.country_code, entry.geo_resolved_at) == ("IT", NOW)


def test_entry_city_must_exist(migrated_session):
    user = _user(migrated_session)
    entry = PoopEntry(
        user_id=user.id,
        season_id=_season(migrated_session).id,
        occurred_at=NOW,
        consistency="normale",
        size="media",
        location="casa",
        xp_awarded=10,
        weight_g=200,
        city_id=1,
    )
    _expect_integrity_error(migrated_session, entry)


def test_geoname_id_is_unique(migrated_session):
    migrated_session.add(_city())
    migrated_session.flush()
    _expect_integrity_error(migrated_session, _city())


def test_reminder_pref_defaults_and_cascade(migrated_session):
    user = _user(migrated_session)
    pref = ReminderPref(user_id=user.id)
    migrated_session.add(pref)
    migrated_session.flush()
    migrated_session.refresh(pref)
    assert (pref.golden_hour, pref.water, pref.overtake, pref.sunday_bulletin) == (
        True,
        True,
        True,
        False,
    )
    assert pref.dm_blocked_at is None
    assert pref.updated_at is not None

    migrated_session.add(ReminderLog(user_id=user.id, kind="water", slot="2027-03-01T09"))
    migrated_session.flush()
    migrated_session.execute(delete(AppUser).where(AppUser.id == user.id))
    assert migrated_session.scalar(select(ReminderPref.user_id)) is None
    assert migrated_session.scalar(select(ReminderLog.user_id)) is None


def test_reminder_log_is_unique_per_user_kind_and_slot(migrated_session):
    user = _user(migrated_session)
    other = _user(migrated_session, telegram_id=2)
    migrated_session.add(ReminderLog(user_id=user.id, kind="water", slot="2027-03-01T09"))
    migrated_session.flush()
    migrated_session.add_all(
        [
            ReminderLog(user_id=user.id, kind="water", slot="2027-03-01T11"),
            ReminderLog(user_id=user.id, kind="golden_hour", slot="2027-03-01T09"),
            ReminderLog(user_id=other.id, kind="water", slot="2027-03-01T09"),
        ]
    )
    migrated_session.flush()
    with pytest.raises(IntegrityError), migrated_session.begin_nested():
        migrated_session.execute(
            insert(ReminderLog).values(user_id=user.id, kind="water", slot="2027-03-01T09")
        )


@pytest.mark.parametrize(
    "kind", ["golden_hour", "water", "overtake", "overtake_close", "sunday_bulletin"]
)
def test_reminder_log_accepts_every_kind(migrated_session, kind):
    user = _user(migrated_session)
    migrated_session.add(ReminderLog(user_id=user.id, kind=kind, slot="s"))
    migrated_session.flush()


@pytest.mark.parametrize("kind", ["", "challenge_started", "Water"])
def test_reminder_log_rejects_unknown_kind(migrated_session, kind):
    user = _user(migrated_session)
    _expect_integrity_error(migrated_session, ReminderLog(user_id=user.id, kind=kind, slot="s"))


def _week(session, week_start=date(2027, 3, 1), week_end=date(2027, 3, 7), **kw) -> ChallengeWeek:
    data = dict(
        season_id=_season(session).id,
        week_start=week_start,
        week_end=week_end,
        kind="fasce",
        team_a="Mattinieri",
        team_b="Nottambuli",
        status="active",
    )
    data.update(kw)
    return ChallengeWeek(**data)


def test_challenge_week_is_unique_per_season_and_start(migrated_session):
    week = _week(migrated_session)
    migrated_session.add(week)
    migrated_session.flush()
    migrated_session.refresh(week)
    assert (week.score_a, week.score_b, week.winner, week.closed_at) == (None, None, None, None)
    migrated_session.add(
        _week(migrated_session, week_start=date(2027, 3, 8), week_end=date(2027, 3, 14))
    )
    migrated_session.flush()
    _expect_integrity_error(migrated_session, _week(migrated_session))


def test_challenge_week_may_be_a_single_day_but_not_end_before_start(migrated_session):
    migrated_session.add(
        _week(migrated_session, week_start=date(2027, 1, 1), week_end=date(2027, 1, 1))
    )
    migrated_session.flush()
    _expect_integrity_error(
        migrated_session,
        _week(migrated_session, week_start=date(2027, 4, 5), week_end=date(2027, 4, 4)),
    )


def test_challenge_week_restricts_season_delete(migrated_session):
    migrated_session.add(_week(migrated_session))
    migrated_session.flush()
    with pytest.raises(IntegrityError), migrated_session.begin_nested():
        migrated_session.execute(delete(Season).where(Season.year == 2027))


def test_challenge_member_defaults_pk_and_team_check(migrated_session):
    user = _user(migrated_session)
    week = _week(migrated_session)
    migrated_session.add(week)
    migrated_session.flush()
    member = ChallengeMember(week_id=week.id, user_id=user.id, team="a")
    migrated_session.add(member)
    migrated_session.flush()
    migrated_session.refresh(member)
    assert member.points == 0
    with pytest.raises(IntegrityError), migrated_session.begin_nested():
        migrated_session.execute(
            insert(ChallengeMember).values(week_id=week.id, user_id=user.id, team="b")
        )


@pytest.mark.parametrize("team", ["", "c", "A"])
def test_challenge_member_rejects_other_teams(migrated_session, team):
    user = _user(migrated_session)
    week = _week(migrated_session)
    migrated_session.add(week)
    migrated_session.flush()
    _expect_integrity_error(
        migrated_session, ChallengeMember(week_id=week.id, user_id=user.id, team=team)
    )


def test_challenge_member_blocks_user_delete(migrated_session):
    user = _user(migrated_session)
    week = _week(migrated_session)
    migrated_session.add(week)
    migrated_session.flush()
    migrated_session.add(ChallengeMember(week_id=week.id, user_id=user.id, team="a"))
    migrated_session.flush()

    with pytest.raises(IntegrityError), migrated_session.begin_nested():
        migrated_session.execute(delete(AppUser).where(AppUser.id == user.id))
    assert migrated_session.scalar(select(ChallengeMember.user_id)) == user.id


def test_challenge_members_cascade_with_the_week(migrated_session):
    user = _user(migrated_session)
    week = _week(migrated_session)
    migrated_session.add(week)
    migrated_session.flush()
    migrated_session.add(ChallengeMember(week_id=week.id, user_id=user.id, team="a"))
    migrated_session.flush()
    migrated_session.execute(delete(ChallengeWeek).where(ChallengeWeek.id == week.id))
    assert migrated_session.scalar(select(ChallengeMember.user_id)) is None
