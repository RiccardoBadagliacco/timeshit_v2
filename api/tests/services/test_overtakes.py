import datetime as dt
import logging

import pytest
from sqlalchemy import select, text

from app.models import AppUser, Outbox, PoopEntry, ReminderLog, UserSeasonStats
from app.schemas.entries import EntryCreate
from app.services import entries as svc
from tests.reminder_support import opted_in

UTC = dt.UTC
# Wednesday 10 March 2027, 11:00 in Rome (UTC+1 until the end of March).
NOON = dt.datetime(2027, 3, 10, 10, 0, tzinfo=UTC)
# Sizes weigh 120 / 180 / 250 / 350 g in the 2027 season.
BOSS = "boss"
KINDS = ("overtake", "overtake_close")


def player(session, telegram_id: int, **fields) -> AppUser:
    user = AppUser(telegram_id=telegram_id, is_member=True, **fields)
    session.add(user)
    session.flush()
    session.add(opted_in(user.id))
    session.flush()
    return user


def log(
    session,
    user: AppUser,
    size: str = BOSS,
    now: dt.datetime = NOON,
    times: int = 1,
    location: str = "casa",
) -> list[int]:
    body = EntryCreate(consistency="normale", size=size, location=location)
    return [
        svc.create_entry(session, user.id, body, now + dt.timedelta(minutes=i)).entry.id
        for i in range(times)
    ]


def alerts(session, *, to: AppUser | None = None, kind: str | None = None) -> list[Outbox]:
    rows = session.scalars(
        select(Outbox)
        .where(Outbox.kind.in_(KINDS if kind is None else (kind,)))
        .order_by(Outbox.id)
    ).all()
    return [r for r in rows if to is None or r.payload["user_id"] == to.id]


@pytest.fixture
def pair(svc_session):
    rival = player(svc_session, 11, first_name="Rival")
    author = player(svc_session, 12, first_name="Author")
    return author, rival


def test_passing_a_rival_queues_one_overtake_with_their_new_rank_and_the_gap(svc_session, pair):
    author, rival = pair
    log(svc_session, rival, times=2)
    log(svc_session, author, times=2)
    assert alerts(svc_session, kind="overtake") == []

    passed_at = NOON + dt.timedelta(minutes=5)
    [entry_id] = log(svc_session, author, now=passed_at)

    [row] = alerts(svc_session, kind="overtake")
    assert row.payload == {
        "user_id": rival.id,
        "actor_user_id": author.id,
        "entry_id": entry_id,
        "slot": f"2027-03-10:{author.handle}",
        "due_at": passed_at.isoformat(),
        "rank": 2,
        "gap_g": 350,
    }
    assert row.next_attempt_at is None
    assert alerts(svc_session, to=author) == []
    [logged] = svc_session.scalars(
        select(ReminderLog).where(ReminderLog.user_id == rival.id, ReminderLog.kind == "overtake")
    )
    assert logged.slot == f"2027-03-10:{author.handle}"


def test_a_tie_is_not_a_pass(svc_session, pair):
    author, rival = pair
    log(svc_session, rival, times=2)
    log(svc_session, author, times=2)
    assert alerts(svc_session) == []


# Sizes: piccola 120 g, media 180 g. Two medias and three piccolas both weigh 360 g.
def test_a_tie_on_kg_is_a_pass_when_the_author_wins_it_on_entries(svc_session, pair):
    author, rival = pair
    log(svc_session, rival, size="media", times=2)
    log(svc_session, author, size="piccola", times=2)
    assert alerts(svc_session, kind="overtake") == []

    log(svc_session, author, size="piccola", now=NOON + dt.timedelta(minutes=5))

    [row] = alerts(svc_session, kind="overtake")
    assert row.payload["user_id"] == rival.id and row.payload["rank"] == 2
    assert row.payload["gap_g"] == 0


def test_a_tie_on_kg_lost_on_entries_is_not_a_pass(svc_session, pair):
    author, rival = pair
    log(svc_session, rival, size="piccola", times=3)
    log(svc_session, author, size="media", times=2)
    assert alerts(svc_session, kind="overtake") == []


def test_a_lead_won_on_a_tie_is_not_announced_again_when_it_grows(svc_session, pair):
    author, rival = pair
    log(svc_session, rival, size="media", times=2)
    log(svc_session, author, size="piccola", times=3)
    assert len(alerts(svc_session, kind="overtake")) == 1

    # The author was already above the rival by entries; the next day's log is no new pass.
    log(svc_session, author, size="piccola", now=NOON + dt.timedelta(days=1))
    assert len(alerts(svc_session, kind="overtake")) == 1


@pytest.mark.parametrize(
    ("author_location", "passes"), [("natura", True), ("casa", False), ("lavoro", False)]
)
def test_a_tie_on_kg_and_entries_is_decided_by_xp(svc_session, pair, author_location, passes):
    author, rival = pair
    log(svc_session, rival, size="media", location="lavoro")
    log(svc_session, author, size="media", location=author_location)
    assert bool(alerts(svc_session, kind="overtake")) is passes


@pytest.mark.parametrize("author_first", [True, False])
def test_a_tie_on_everything_is_decided_by_the_internal_id(svc_session, author_first):
    first = player(svc_session, 21, first_name="First")
    second = player(svc_session, 22, first_name="Second")
    author, rival = (first, second) if author_first else (second, first)
    log(svc_session, rival, size="media")
    log(svc_session, author, size="media")
    assert bool(alerts(svc_session, kind="overtake")) is author_first


def test_the_first_entry_of_a_player_can_pass_a_lighter_rival(svc_session, pair):
    author, rival = pair
    log(svc_session, rival, size="piccola")
    log(svc_session, author)

    [row] = alerts(svc_session, to=rival)
    assert row.kind == "overtake" and row.payload["gap_g"] == 230 and row.payload["rank"] == 2


def test_getting_within_a_kilo_queues_a_close_alert_only_the_first_time(svc_session, pair):
    author, rival = pair
    log(svc_session, rival, times=4)
    log(svc_session, author)
    assert alerts(svc_session) == []

    log(svc_session, author, now=NOON + dt.timedelta(minutes=5))
    [row] = alerts(svc_session, kind="overtake_close")
    assert row.payload["user_id"] == rival.id and row.payload["gap_g"] == 700

    log(svc_session, author, now=NOON + dt.timedelta(minutes=6))
    assert len(alerts(svc_session, kind="overtake_close")) == 1
    assert alerts(svc_session, kind="overtake") == []


def test_a_close_alert_needs_the_author_strictly_below_and_the_gap_to_have_been_wider(
    svc_session, pair
):
    author, rival = pair
    log(svc_session, rival, times=2)
    log(svc_session, author)
    log(svc_session, author, size="piccola", now=NOON + dt.timedelta(minutes=5))
    # 700 vs 470: the author was a kilo or less behind already, so a smaller gap is not news.
    assert alerts(svc_session, to=rival) == []


def test_the_same_pass_is_announced_once_a_day_per_author_and_again_the_next_day(svc_session, pair):
    author, rival = pair
    log(svc_session, rival, times=2)
    log(svc_session, author, times=3)
    log(svc_session, rival, times=3, now=NOON + dt.timedelta(minutes=10))
    log(svc_session, author, times=3, now=NOON + dt.timedelta(minutes=20))
    assert len(alerts(svc_session, to=rival, kind="overtake")) == 1

    tomorrow = NOON + dt.timedelta(days=1)
    log(svc_session, rival, times=3, now=tomorrow)
    log(svc_session, author, times=3, now=tomorrow + dt.timedelta(minutes=20))
    rows = alerts(svc_session, to=rival, kind="overtake")
    assert [r.payload["slot"].split(":")[0] for r in rows] == ["2027-03-10", "2027-03-11"]


def test_every_rival_who_is_passed_gets_their_own_row(svc_session, pair):
    author, rival = pair
    third = player(svc_session, 13)
    log(svc_session, rival, times=2)
    log(svc_session, third, times=1)
    log(svc_session, author, times=3)

    rows = alerts(svc_session, kind="overtake")
    assert {r.payload["user_id"]: r.payload["rank"] for r in rows} == {rival.id: 2, third.id: 3}


@pytest.mark.parametrize(
    "prefs",
    [{"overtake": False}, {"dm_blocked_at": NOON}],
    ids=["switched-off", "dm-refused"],
)
def test_a_rival_who_opted_out_or_cannot_be_reached_is_not_queued(svc_session, pair, prefs):
    author, rival = pair
    svc_session.merge(opted_in(rival.id, **prefs))
    svc_session.flush()
    log(svc_session, rival, times=2)
    log(svc_session, author, times=3)
    assert alerts(svc_session) == []
    assert svc_session.scalars(select(ReminderLog)).all() == []


def test_the_other_switches_do_not_matter_and_a_pref_row_defaults_to_on(svc_session, pair):
    author, rival = pair
    svc_session.merge(opted_in(rival.id, golden_hour=False, water=False))
    svc_session.flush()
    log(svc_session, rival, times=2)
    log(svc_session, author, times=3)
    assert len(alerts(svc_session, to=rival)) == 1


def test_a_rival_who_left_the_group_hears_nothing(svc_session, pair):
    author, rival = pair
    log(svc_session, rival, times=2)
    rival.is_member = False
    svc_session.flush()
    log(svc_session, author, times=3)
    assert alerts(svc_session) == []


@pytest.mark.parametrize(
    ("at", "release"),
    [
        (dt.datetime(2027, 3, 10, 21, 0, tzinfo=UTC), dt.datetime(2027, 3, 11, 7, 0, tzinfo=UTC)),
        (dt.datetime(2027, 3, 10, 21, 59, tzinfo=UTC), dt.datetime(2027, 3, 11, 7, 0, tzinfo=UTC)),
        (dt.datetime(2027, 3, 11, 0, 30, tzinfo=UTC), dt.datetime(2027, 3, 11, 7, 0, tzinfo=UTC)),
        (dt.datetime(2027, 3, 11, 6, 59, tzinfo=UTC), dt.datetime(2027, 3, 11, 7, 0, tzinfo=UTC)),
        (dt.datetime(2027, 3, 11, 7, 0, tzinfo=UTC), None),
        (dt.datetime(2027, 3, 10, 20, 59, tzinfo=UTC), None),
        # Summer time: 22:00 in Rome is 20:00 UTC and the morning after starts at 06:00 UTC.
        (dt.datetime(2027, 7, 14, 20, 0, tzinfo=UTC), dt.datetime(2027, 7, 15, 6, 0, tzinfo=UTC)),
    ],
)
def test_quiet_hours_hold_the_dm_until_eight_in_the_morning(svc_session, pair, at, release):
    author, rival = pair
    log(svc_session, rival, times=2, now=at - dt.timedelta(minutes=30))
    log(svc_session, author, times=2, now=at - dt.timedelta(minutes=20))
    log(svc_session, author, now=at)

    [row] = alerts(svc_session, kind="overtake")
    assert row.next_attempt_at == release
    assert row.payload["due_at"] == (release or at).isoformat()


def test_the_slot_day_follows_the_rome_calendar(svc_session, pair):
    author, rival = pair
    late = dt.datetime(2027, 3, 10, 23, 30, tzinfo=UTC)
    log(svc_session, rival, times=2, now=late - dt.timedelta(minutes=30))
    log(svc_session, author, times=2, now=late - dt.timedelta(minutes=20))
    log(svc_session, author, now=late)
    [row] = alerts(svc_session, kind="overtake")
    assert row.payload["slot"] == f"2027-03-11:{author.handle}"


def test_a_failing_overtake_alert_still_saves_the_entry_and_logs_only_what_failed(
    svc_session, pair, monkeypatch, caplog
):
    author, rival = pair
    log(svc_session, rival, times=2)
    monkeypatch.setattr(logging.getLogger(svc.logger.name), "disabled", False)
    caplog.set_level(logging.DEBUG)

    def broken(session, entry, now):
        session.add(ReminderLog(user_id=rival.id, kind="overtake", slot="half-done"))
        session.flush()
        session.execute(text("SELECT 1 / 0"))

    monkeypatch.setattr(svc, "enqueue_overtakes", broken)

    [entry_id] = log(svc_session, author, now=NOON + dt.timedelta(minutes=5))

    saved = svc_session.get(PoopEntry, entry_id)
    assert saved is not None and saved.deleted_at is None
    stats = svc_session.scalars(
        select(UserSeasonStats).where(UserSeasonStats.user_id == author.id)
    ).one()
    assert stats.total == 1
    assert svc_session.scalars(select(Outbox).where(Outbox.kind == "entry_created")).all()
    assert svc_session.scalars(select(ReminderLog)).all() == []
    assert f"overtake alerts failed for entry {entry_id}: DataError" in caplog.text
    assert "division" not in caplog.text.lower()


def test_the_overtake_rolls_back_with_the_entry(svc_session, pair):
    author, rival = pair
    log(svc_session, rival, times=2)
    log(svc_session, author, times=2)
    nested = svc_session.begin_nested()
    log(svc_session, author, now=NOON + dt.timedelta(minutes=5))
    assert len(alerts(svc_session)) == 1
    nested.rollback()
    assert alerts(svc_session) == []
    assert svc_session.scalars(select(ReminderLog)).all() == []
