import datetime as dt
import re
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest
from freezegun import freeze_time
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.bot import scheduler
from app.models import AppUser, Outbox, PoopEntry, ReminderLog, ReminderPref, Season, WaterLog
from app.models.water import MAX_WATER_LOG_ML
from app.services import reminder_rules as rules
from tests.bot.conftest import add_entry, add_user

UTC = dt.UTC
Sessions = Callable[[], Session]

# Wednesday 10 March 2027; Rome is UTC+1 until 28 March.
GOLDEN = dt.datetime(2027, 3, 10, 9, 0, tzinfo=UTC)
ELEVEN = dt.datetime(2027, 3, 10, 10, 0, tzinfo=UTC)
SUNDAY = dt.datetime(2027, 3, 14, 20, 0, tzinfo=UTC)
GOAL = 2000


def outbox(sessions: Sessions, kind: str | None = None) -> list[Outbox]:
    with sessions() as session:
        stmt = select(Outbox).order_by(Outbox.id)
        if kind is not None:
            stmt = stmt.where(Outbox.kind == kind)
        return list(session.scalars(stmt))


def logged(sessions: Sessions) -> list[tuple[int, str, str]]:
    with sessions() as session:
        return [
            (r.user_id, r.kind, r.slot)
            for r in session.scalars(select(ReminderLog).order_by(ReminderLog.user_id))
        ]


def prefs(sessions: Sessions, user_id: int, **fields) -> None:
    with sessions() as session:
        session.add(ReminderPref(user_id=user_id, **fields))
        session.commit()


def drink(sessions: Sessions, user_id: int, ml: int, at: dt.datetime) -> None:
    with sessions() as session:
        season = session.scalar(select(Season).where(Season.starts_at <= at, Season.ends_at > at))
        while ml > 0:
            part = min(ml, MAX_WATER_LOG_ML)
            session.add(
                WaterLog(user_id=user_id, season_id=season.id, occurred_at=at, amount_ml=part)
            )
            ml -= part
        session.commit()


def set_member(sessions: Sessions, user_id: int, member: bool) -> None:
    with sessions() as session:
        session.get(AppUser, user_id).is_member = member
        session.commit()


def advisory_lock_held_by_another_session(sessions: Sessions, job: str):
    session = sessions()
    session.execute(
        text("SELECT pg_advisory_xact_lock(CAST(:k AS integer), hashtext(:job))"),
        {"k": scheduler.SCHED_KEY, "job": job},
    )
    return session


@pytest.fixture
def users(sessions) -> dict[str, int]:
    return {name: add_user(sessions, telegram_id=100 + i) for i, name in enumerate("abc")}


# golden hour


def test_golden_hour_queues_a_dm_for_each_member_without_a_log_today(sessions, users):
    add_entry(sessions, users["a"], now=GOLDEN - dt.timedelta(hours=1))

    assert scheduler.golden_hour(sessions, GOLDEN) == 2

    rows = outbox(sessions, "golden_hour")
    assert [r.payload["user_id"] for r in rows] == [users["b"], users["c"]]
    assert rows[0].payload == {
        "user_id": users["b"],
        "slot": "2027-03-10",
        "due_at": GOLDEN.isoformat(),
    }
    assert rows[0].next_attempt_at is None
    assert {(uid, k, s) for uid, k, s in logged(sessions) if k == "golden_hour"} == {
        (users["b"], "golden_hour", "2027-03-10"),
        (users["c"], "golden_hour", "2027-03-10"),
    }


def test_golden_hour_slot_and_due_time_are_the_rome_day_and_ten_oclock(sessions, users):
    late = GOLDEN + dt.timedelta(minutes=14)
    scheduler.golden_hour(sessions, late)
    assert {r.payload["due_at"] for r in outbox(sessions, "golden_hour")} == {GOLDEN.isoformat()}


def test_a_log_made_yesterday_or_deleted_today_does_not_count(sessions, users):
    add_entry(sessions, users["a"], now=GOLDEN - dt.timedelta(days=1))
    entry_id = add_entry(sessions, users["b"], now=GOLDEN - dt.timedelta(hours=1))
    with sessions() as session:
        entry = session.get(PoopEntry, entry_id)
        entry.deleted_at, entry.deleted_by = GOLDEN, "user"
        session.commit()

    scheduler.golden_hour(sessions, GOLDEN)

    assert {r.payload["user_id"] for r in outbox(sessions, "golden_hour")} == set(users.values())


def test_an_entry_just_after_midnight_in_rome_is_a_log_of_the_new_day(sessions, users):
    # 23:30 UTC on the 9th is 00:30 on the 10th in Rome.
    add_entry(sessions, users["a"], now=dt.datetime(2027, 3, 9, 23, 30, tzinfo=UTC))
    scheduler.golden_hour(sessions, GOLDEN)
    assert users["a"] not in {r.payload["user_id"] for r in outbox(sessions, "golden_hour")}


@pytest.mark.parametrize(
    ("job", "switch"),
    [("golden_hour", "golden_hour"), ("water", "water")],
)
def test_a_switched_off_user_is_skipped_and_the_others_keep_theirs(sessions, users, job, switch):
    prefs(sessions, users["a"], **{switch: False})
    prefs(sessions, users["b"], **{"overtake": False})
    now = GOLDEN if job == "golden_hour" else ELEVEN

    getattr(scheduler, job)(sessions, now)

    assert {r.payload["user_id"] for r in outbox(sessions, job)} == {users["b"], users["c"]}


def test_a_user_who_refused_dms_is_skipped_until_the_block_is_cleared(sessions, users):
    prefs(sessions, users["a"], dm_blocked_at=GOLDEN - dt.timedelta(days=3))

    scheduler.golden_hour(sessions, GOLDEN)
    assert users["a"] not in {r.payload["user_id"] for r in outbox(sessions, "golden_hour")}

    with sessions() as session:
        session.get(ReminderPref, users["a"]).dm_blocked_at = None
        session.commit()
    scheduler.golden_hour(sessions, GOLDEN + dt.timedelta(minutes=1))
    assert users["a"] in {r.payload["user_id"] for r in outbox(sessions, "golden_hour")}


def test_non_members_are_skipped(sessions, users):
    set_member(sessions, users["c"], False)
    scheduler.golden_hour(sessions, GOLDEN)
    assert {r.payload["user_id"] for r in outbox(sessions, "golden_hour")} == {
        users["a"],
        users["b"],
    }


@pytest.mark.parametrize(
    "when",
    [
        dt.datetime(2028, 3, 10, 9, 0, tzinfo=UTC),
        dt.datetime(2025, 3, 10, 9, 0, tzinfo=UTC),
    ],
)
def test_nothing_is_queued_outside_a_live_season(sessions, users, when):
    assert scheduler.golden_hour(sessions, when) == 0
    assert scheduler.water(sessions, when.replace(hour=10)) == 0
    assert outbox(sessions) == [] and logged(sessions) == []


def test_the_last_instant_of_a_season_is_not_live(sessions, users):
    with sessions() as session:
        ends = session.scalar(select(Season.ends_at).where(Season.year == 2027))
    assert scheduler.golden_hour(sessions, ends - dt.timedelta(hours=14)) == 3
    assert scheduler.golden_hour(sessions, ends) == 0


def test_running_a_tick_twice_queues_one_row_per_user(sessions, users):
    assert scheduler.golden_hour(sessions, GOLDEN) == 3
    assert scheduler.golden_hour(sessions, GOLDEN + dt.timedelta(minutes=5)) == 0
    assert len(outbox(sessions, "golden_hour")) == 3
    assert len(logged(sessions)) == 3


def test_the_next_day_is_a_new_slot(sessions, users):
    scheduler.golden_hour(sessions, GOLDEN)
    assert scheduler.golden_hour(sessions, GOLDEN + dt.timedelta(days=1)) == 3
    assert len(outbox(sessions, "golden_hour")) == 6


def test_a_held_lock_makes_the_run_skip_and_a_later_run_proceed(sessions, users):
    holder = advisory_lock_held_by_another_session(sessions, "golden_hour")
    try:
        assert scheduler.golden_hour(sessions, GOLDEN) == 0
        assert outbox(sessions) == [] and logged(sessions) == []
        # Another job has its own key.
        assert scheduler.water(sessions, ELEVEN) == 3
    finally:
        holder.rollback()
        holder.close()
    assert scheduler.golden_hour(sessions, GOLDEN) == 3


def test_the_lock_is_the_documented_two_key_form(sessions, users):
    holder = advisory_lock_held_by_another_session(sessions, "golden_hour")
    try:
        with sessions() as session:
            held = session.execute(
                text(
                    "SELECT classid, objid FROM pg_locks WHERE locktype = 'advisory' "
                    "AND classid = CAST(:k AS oid) AND granted"
                ),
                {"k": scheduler.SCHED_KEY},
            ).all()
            assert len(held) == 1
    finally:
        holder.rollback()
        holder.close()


def test_two_runs_at_the_same_moment_queue_one_row_per_user(sessions, users):
    barrier = threading.Barrier(4)

    def tick() -> int:
        barrier.wait()
        return scheduler.golden_hour(sessions, GOLDEN)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = [f.result() for f in [pool.submit(tick) for _ in range(4)]]

    assert sum(results) == 3
    assert len(outbox(sessions, "golden_hour")) == 3
    assert len(logged(sessions)) == 3


def test_the_log_alone_stops_a_double_when_the_lock_is_not_enough(sessions, users):
    with sessions() as session:
        session.add(ReminderLog(user_id=users["a"], kind="golden_hour", slot="2027-03-10"))
        session.commit()
    assert scheduler.golden_hour(sessions, GOLDEN) == 2
    assert users["a"] not in {r.payload["user_id"] for r in outbox(sessions, "golden_hour")}


@freeze_time("2027-03-10T09:00:00Z")
def test_without_an_explicit_time_the_clock_decides(sessions, users):
    assert scheduler.golden_hour(sessions) == 3
    assert {r.payload["slot"] for r in outbox(sessions, "golden_hour")} == {"2027-03-10"}


# water


@pytest.mark.parametrize(
    ("hour", "ml", "behind"),
    [
        (9, 153, True),
        (9, 154, False),
        (11, 461, True),
        (11, 462, False),
        (15, 1076, True),
        (15, 1077, False),
        (21, 1999, True),
        (21, 2000, False),
        (21, 2600, False),
        (8, 0, False),
        (7, 0, False),
        (23, 1999, True),
        (23, 2000, False),
    ],
)
def test_the_pace_math_at_the_slot_edges(hour, ml, behind):
    assert rules.is_behind(ml, GOAL, hour) is behind


def test_water_goes_only_to_those_under_the_pace_at_the_slot(sessions, users):
    drink(sessions, users["a"], 461, ELEVEN - dt.timedelta(hours=1))
    drink(sessions, users["b"], 462, ELEVEN - dt.timedelta(hours=1))

    assert scheduler.water(sessions, ELEVEN) == 2

    rows = outbox(sessions, "water")
    assert [r.payload["user_id"] for r in rows] == [users["a"], users["c"]]
    assert rows[0].payload == {
        "user_id": users["a"],
        "slot": "2027-03-10T11",
        "due_at": ELEVEN.isoformat(),
        "goal_ml": GOAL,
    }


def test_several_drinks_add_up_and_yesterdays_do_not_count(sessions, users):
    for ml in (200, 262):
        drink(sessions, users["a"], ml, ELEVEN - dt.timedelta(hours=2))
    drink(sessions, users["b"], 1900, ELEVEN - dt.timedelta(days=1))

    scheduler.water(sessions, ELEVEN)

    assert {r.payload["user_id"] for r in outbox(sessions, "water")} == {users["b"], users["c"]}


def test_a_drink_after_midnight_in_rome_belongs_to_the_new_day(sessions, users):
    drink(sessions, users["a"], 1900, dt.datetime(2027, 3, 9, 23, 10, tzinfo=UTC))
    scheduler.water(sessions, dt.datetime(2027, 3, 10, 8, 0, tzinfo=UTC))
    assert users["a"] not in {r.payload["user_id"] for r in outbox(sessions, "water")}


def test_every_slot_of_the_day_is_its_own_reminder(sessions, users):
    hours = rules.WATER_HOURS
    for hour in hours:
        assert scheduler.water(sessions, dt.datetime(2027, 3, 10, hour - 1, 2, tzinfo=UTC)) == 3
    assert [r.payload["slot"] for r in outbox(sessions, "water")][::3] == [
        f"2027-03-10T{h:02d}" for h in hours
    ]
    assert scheduler.water(sessions, dt.datetime(2027, 3, 10, 10, 5, tzinfo=UTC)) == 0


@pytest.mark.parametrize("hour", range(24))
def test_only_the_seven_slot_hours_queue_anything(sessions, users, hour):
    queued = scheduler.water(sessions, dt.datetime(2027, 3, 10, hour, 5, tzinfo=rules.ROME))
    assert queued == (3 if hour in rules.WATER_HOURS else 0)


def test_water_runs_twice_without_doubling_and_at_8_nobody_is_behind(sessions, users):
    assert scheduler.water(sessions, ELEVEN) == 3
    assert scheduler.water(sessions, ELEVEN + dt.timedelta(minutes=3)) == 0
    assert len(outbox(sessions, "water")) == 3


def test_water_with_two_concurrent_runs_queues_one_row_each(sessions, users):
    barrier = threading.Barrier(3)

    def tick() -> int:
        barrier.wait()
        return scheduler.water(sessions, ELEVEN)

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = [f.result() for f in [pool.submit(tick) for _ in range(3)]]
    assert sum(results) == 3 and len(outbox(sessions, "water")) == 3


# sunday bulletin


def fake_report(week_from="2027-03-08", week_to="2027-03-14", score=72, peak=7):
    return SimpleNamespace(
        regularity=SimpleNamespace(
            week_from=dt.date.fromisoformat(week_from),
            week_to=dt.date.fromisoformat(week_to),
            entries=9,
            active_days=6,
            score=score,
        ),
        peak_hour=peak,
    )


def fake_week(score_a=12, score_b=9):
    return SimpleNamespace(
        teams=[
            SimpleNamespace(key="a", name="Mattinieri", score=score_a),
            SimpleNamespace(key="b", name="Nottambuli", score=score_b),
        ]
    )


@pytest.fixture
def bulletin_calls(monkeypatch):
    calls = []

    def bulletin(session, user_id, season, now):
        calls.append((user_id, season.year, now))
        return fake_report()

    monkeypatch.setattr(scheduler.bulletin_svc, "bulletin", bulletin)
    monkeypatch.setattr(scheduler.challenge_svc, "current", lambda *a, **k: fake_week())
    return calls


def test_the_sunday_bulletin_is_opt_in(sessions, users, bulletin_calls):
    assert scheduler.sunday_bulletin(sessions, SUNDAY) == 0
    prefs(sessions, users["b"], sunday_bulletin=True)
    prefs(sessions, users["c"], sunday_bulletin=True, dm_blocked_at=SUNDAY)

    assert scheduler.sunday_bulletin(sessions, SUNDAY) == 1

    [row] = outbox(sessions, "sunday_bulletin")
    assert row.payload == {
        "user_id": users["b"],
        "slot": "2027-03-08",
        "due_at": SUNDAY.isoformat(),
        "week_from": "2027-03-08",
        "week_to": "2027-03-14",
        "entries": 9,
        "active_days": 6,
        "score": 72,
        "peak_hour": 7,
        "challenge": {"team": "Mattinieri", "lead": 12, "trail": 9},
    }
    assert bulletin_calls == [(users["b"], 2027, SUNDAY)]
    assert logged(sessions) == [(users["b"], "sunday_bulletin", "2027-03-08")]


def test_the_sunday_bulletin_is_queued_once_per_week(sessions, users, bulletin_calls):
    prefs(sessions, users["a"], sunday_bulletin=True)
    assert scheduler.sunday_bulletin(sessions, SUNDAY) == 1
    assert scheduler.sunday_bulletin(sessions, SUNDAY + dt.timedelta(minutes=3)) == 0
    assert scheduler.sunday_bulletin(sessions, SUNDAY + dt.timedelta(days=7)) == 1
    assert [r.payload["slot"] for r in outbox(sessions)] == ["2027-03-08", "2027-03-15"]
    assert len(bulletin_calls) == 2


@pytest.mark.parametrize(
    ("week", "line"),
    [(fake_week(5, 5), {"team": None, "lead": 5, "trail": 5}), (None, None)],
    ids=["draw", "no-challenge"],
)
def test_a_draw_and_a_missing_challenge_are_carried_as_they_are(
    sessions, users, bulletin_calls, monkeypatch, week, line
):
    prefs(sessions, users["a"], sunday_bulletin=True)
    prefs(sessions, users["b"], sunday_bulletin=True)
    monkeypatch.setattr(scheduler.challenge_svc, "current", lambda *a, **k: week)

    scheduler.sunday_bulletin(sessions, SUNDAY)

    assert [r.payload["challenge"] for r in outbox(sessions)] == [line, line]


def test_the_challenge_is_read_once_for_the_whole_job(sessions, users, bulletin_calls, monkeypatch):
    for uid in users.values():
        prefs(sessions, uid, sunday_bulletin=True)
    reads = []

    def current(session, user_id, season, now, **kwargs):
        reads.append(user_id)
        return fake_week()

    monkeypatch.setattr(scheduler.challenge_svc, "current", current)

    assert scheduler.sunday_bulletin(sessions, SUNDAY) == 3
    assert len(reads) == 1


def test_a_failing_challenge_read_costs_the_line_not_the_bulletins(
    sessions, users, bulletin_calls, monkeypatch, loud_logs
):
    for uid in users.values():
        prefs(sessions, uid, sunday_bulletin=True)

    def current(*args, **kwargs):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(scheduler.challenge_svc, "current", current)

    assert scheduler.sunday_bulletin(sessions, SUNDAY) == 3
    assert {r.payload["challenge"] for r in outbox(sessions)} == {None}
    assert "RuntimeError" in loud_logs.text and "secret detail" not in loud_logs.text


def test_one_failing_user_does_not_cost_the_others_their_bulletin(
    sessions, users, monkeypatch, loud_logs
):
    for uid in users.values():
        prefs(sessions, uid, sunday_bulletin=True)

    def bulletin(session, user_id, season, now):
        if user_id == users["b"]:
            raise RuntimeError("boom")
        return fake_report(peak=None, score=None)

    monkeypatch.setattr(scheduler.bulletin_svc, "bulletin", bulletin)
    monkeypatch.setattr(scheduler.challenge_svc, "current", lambda *a: None)

    assert scheduler.sunday_bulletin(sessions, SUNDAY) == 2

    assert {r.payload["user_id"] for r in outbox(sessions)} == {users["a"], users["c"]}
    assert users["b"] not in {uid for uid, _, _ in logged(sessions)}
    assert "RuntimeError" in loud_logs.text and "boom" not in loud_logs.text


def test_the_sunday_bulletin_respects_a_held_lock_and_the_season(sessions, users, bulletin_calls):
    prefs(sessions, users["a"], sunday_bulletin=True)
    holder = advisory_lock_held_by_another_session(sessions, "sunday_bulletin")
    try:
        assert scheduler.sunday_bulletin(sessions, SUNDAY) == 0
    finally:
        holder.rollback()
        holder.close()
    assert scheduler.sunday_bulletin(sessions, dt.datetime(2028, 3, 12, 20, 0, tzinfo=UTC)) == 0
    assert bulletin_calls == [] and outbox(sessions) == []


# challenge rollover


def test_the_rollover_job_closes_the_week_and_trims_the_log(sessions, users, monkeypatch):
    now = dt.datetime(2027, 3, 14, 23, 5, tzinfo=UTC)
    called = []
    monkeypatch.setattr(
        scheduler.challenge_svc, "rollover", lambda session, at: called.append((session, at))
    )
    with sessions() as session:
        session.add_all(
            [
                ReminderLog(user_id=users["a"], kind="water", slot="old"),
                ReminderLog(user_id=users["a"], kind="water", slot="fresh"),
            ]
        )
        session.flush()
        session.execute(
            text("UPDATE reminder_log SET created_at = :at WHERE slot = 'old'"),
            {"at": now - dt.timedelta(days=61)},
        )
        session.execute(
            text("UPDATE reminder_log SET created_at = :at WHERE slot = 'fresh'"),
            {"at": now - dt.timedelta(days=59)},
        )
        session.commit()

    assert scheduler.challenge_rollover(sessions, now) is True

    assert [at for _, at in called] == [now]
    assert [s for _, _, s in logged(sessions)] == ["fresh"]


def test_the_rollover_job_skips_when_another_run_holds_the_lock(sessions, monkeypatch):
    called = []
    monkeypatch.setattr(scheduler.challenge_svc, "rollover", lambda *a: called.append(a))
    holder = advisory_lock_held_by_another_session(sessions, "challenge_rollover")
    try:
        assert scheduler.challenge_rollover(sessions, GOLDEN) is False
    finally:
        holder.rollback()
        holder.close()
    assert called == []


def test_a_failing_rollover_leaves_the_log_untouched(sessions, users, monkeypatch):
    def boom(session, now):
        raise RuntimeError("no")

    monkeypatch.setattr(scheduler.challenge_svc, "rollover", boom)
    with sessions() as session:
        session.add(ReminderLog(user_id=users["a"], kind="water", slot="old"))
        session.flush()
        session.execute(text("UPDATE reminder_log SET created_at = now() - interval '90 days'"))
        session.commit()
    with pytest.raises(RuntimeError):
        scheduler.challenge_rollover(sessions, dt.datetime.now(UTC))
    assert len(logged(sessions)) == 1


def test_the_jobs_log_kinds_and_counts_and_nothing_about_people(sessions, users, loud_logs):
    for uid in users.values():
        prefs(sessions, uid, sunday_bulletin=True)
    scheduler.golden_hour(sessions, GOLDEN)
    scheduler.water(sessions, ELEVEN)

    assert "golden_hour" in loud_logs.text and "water" in loud_logs.text
    assert not re.search(r"Mario|mario|\b10[0-2]\b", loud_logs.text)
