import asyncio
import datetime as dt
from collections.abc import Callable
from typing import Any

import pytest
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
)
from aiogram.methods import SendMessage
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.bot import scheduler
from app.bot.dispatcher import OutboxDispatcher
from app.bot.formatting import GOLDEN_HOUR_TEXT, water_text
from app.models import AppUser, Outbox, PoopEntry, ReminderPref
from app.services import reminder_rules as rules
from tests.bot.conftest import GROUP_ID, NOW, add_entry, add_user

Sessions = Callable[[], Session]
UTC = dt.UTC
ORIGIN = "https://timeshit.example"
SEND = SendMessage(chat_id=1, text="x")
TELEGRAM_ID = 4242
# NOW is 11:00 in Rome; the slots below are the ones the scheduler would have used.
GOLDEN_DUE = dt.datetime(2027, 3, 10, 9, 0, tzinfo=UTC)
WATER_DUE = dt.datetime(2027, 3, 10, 14, 0, tzinfo=UTC)


def run(coro):
    return asyncio.run(coro)


def add_row(sessions: Sessions, kind: str, payload: dict[str, Any], **columns) -> int:
    with sessions() as session:
        row = Outbox(kind=kind, payload=payload, **columns)
        session.add(row)
        session.commit()
        return row.id


def reminder(kind: str, user_id: int, slot: str, due: dt.datetime, **extra) -> dict[str, Any]:
    return {"user_id": user_id, "slot": slot, "due_at": due.isoformat(), **extra}


def get(sessions: Sessions, outbox_id: int) -> Outbox:
    with sessions() as session:
        return session.get(Outbox, outbox_id)


def pref(sessions: Sessions, user_id: int) -> ReminderPref | None:
    with sessions() as session:
        return session.get(ReminderPref, user_id)


def dispatcher(make_dispatcher, bot, **overrides) -> OutboxDispatcher:
    return make_dispatcher(bot, origin=ORIGIN, **overrides)


@pytest.fixture
def user(sessions) -> int:
    return add_user(sessions, telegram_id=TELEGRAM_ID, first_name="Mario", username="mario")


@pytest.fixture
def at_half_past_ten_rome(clock):
    clock.now = dt.datetime(2027, 3, 10, 9, 30, tzinfo=UTC)
    return clock


def golden(sessions, user_id, slot="2027-03-10", due=GOLDEN_DUE) -> int:
    return add_row(sessions, "golden_hour", reminder("golden_hour", user_id, slot, due))


def water(sessions, user_id, slot="2027-03-10T15", due=WATER_DUE) -> int:
    return add_row(sessions, "water", reminder("water", user_id, slot, due))


# golden hour


def test_the_golden_hour_goes_to_the_user_private_chat_with_the_mini_app_button(
    sessions, user, fake_bot, make_dispatcher, at_half_past_ten_rome
):
    outbox_id = golden(sessions, user)

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    [sent] = fake_bot.sent
    assert sent.chat_id == TELEGRAM_ID != GROUP_ID
    assert sent.text == (
        "Sono le 10 e oggi ancora niente. L'ora d'oro è passata: quando arriva, mettila a verbale."
    )
    assert sent.parse_mode == "HTML"
    button = sent.reply_markup.inline_keyboard[0][0]
    assert button.web_app.url == f"{ORIGIN}/wc/" and button.text == "Apri Timeshit"
    assert get(sessions, outbox_id).sent_at is not None


def test_no_button_without_an_origin(
    sessions, user, fake_bot, make_dispatcher, at_half_past_ten_rome
):
    golden(sessions, user)
    run(make_dispatcher(fake_bot).run_once())
    assert fake_bot.sent[0].reply_markup is None and fake_bot.sent[0].text == GOLDEN_HOUR_TEXT


def test_a_log_made_since_queueing_cancels_the_golden_hour(
    sessions, user, fake_bot, make_dispatcher, at_half_past_ten_rome
):
    outbox_id = golden(sessions, user)
    add_entry(sessions, user, now=dt.datetime(2027, 3, 10, 9, 10, tzinfo=UTC))

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    assert [m for m in fake_bot.sent if m.chat_id == TELEGRAM_ID] == []
    assert get(sessions, outbox_id).sent_at is not None


def test_a_log_of_another_day_or_a_deleted_one_does_not_cancel_it(
    sessions, user, fake_bot, make_dispatcher, at_half_past_ten_rome
):
    from tests.bot.conftest import remove_entry

    add_entry(sessions, user, now=dt.datetime(2027, 3, 9, 9, 10, tzinfo=UTC))
    today = add_entry(sessions, user, now=dt.datetime(2027, 3, 10, 8, 0, tzinfo=UTC))
    remove_entry(sessions, user, today, now=dt.datetime(2027, 3, 10, 8, 5, tzinfo=UTC))
    golden(sessions, user)

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    assert [m.chat_id for m in fake_bot.sent if m.text == GOLDEN_HOUR_TEXT] == [TELEGRAM_ID]


# water


def test_water_is_a_plain_nudge_to_the_private_chat(
    sessions, user, fake_bot, make_dispatcher, clock
):
    clock.now = WATER_DUE + dt.timedelta(minutes=2)
    water(sessions, user)

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    [sent] = fake_bot.sent
    assert sent.chat_id == TELEGRAM_ID != GROUP_ID
    assert sent.text == water_text(15)
    assert sent.text.startswith("💧 <b>ORA DELL'ACQUA</b> · 15:00\n\n<blockquote><i>Calo")
    assert "<code>▰▰▰▰▱▱▱</code>  <b>4/7</b> · 1,1 L su 2 L" in sent.text
    assert sent.parse_mode == "HTML"
    assert sent.reply_markup is None


@pytest.mark.parametrize("hour", rules.WATER_HOURS)
def test_water_goes_out_at_every_slot_whatever_the_hour(
    sessions, user, fake_bot, make_dispatcher, clock, hour
):
    due = rules.rome_at(dt.date(2027, 3, 10), hour)
    clock.now = due + dt.timedelta(minutes=1)
    outbox_id = water(sessions, user, slot=f"2027-03-10T{hour:02d}", due=due)

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    assert [(m.chat_id, m.text) for m in fake_bot.sent] == [(TELEGRAM_ID, water_text(hour))]
    assert get(sessions, outbox_id).sent_at is not None


def test_water_with_an_unreadable_slot_is_dropped(sessions, user, fake_bot, make_dispatcher, clock):
    clock.now = WATER_DUE
    outbox_id = water(sessions, user, slot="soon")
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    assert fake_bot.sent == [] and get(sessions, outbox_id).sent_at is not None


def test_water_queued_by_the_scheduler_reaches_only_the_private_chat_of_enabled_members(
    sessions, fake_bot, make_dispatcher, clock
):
    users = {n: add_user(sessions, telegram_id=500 + i) for i, n in enumerate("abcd")}
    with sessions() as session:
        session.add(ReminderPref(user_id=users["b"], water=False))
        session.add(ReminderPref(user_id=users["c"], dm_blocked_at=NOW - dt.timedelta(days=2)))
        session.commit()
    assert scheduler.water(sessions, NOW + dt.timedelta(minutes=2)) == 2
    clock.now = NOW + dt.timedelta(minutes=3)

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    assert sorted(m.chat_id for m in fake_bot.sent) == [500, 503]
    assert all(m.chat_id != GROUP_ID and m.text == water_text(11) for m in fake_bot.sent)


# staleness and eligibility at send time


@pytest.mark.parametrize(
    ("late_by", "sent"),
    [
        (dt.timedelta(minutes=59), True),
        (dt.timedelta(hours=1), True),
        (dt.timedelta(minutes=61), False),
    ],
)
def test_a_reminder_more_than_an_hour_late_is_dropped_and_marked_done(
    sessions, user, fake_bot, make_dispatcher, clock, late_by, sent
):
    clock.now = GOLDEN_DUE + late_by
    outbox_id = golden(sessions, user)

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    assert len(fake_bot.sent) == (1 if sent else 0)
    row = get(sessions, outbox_id)
    assert row.sent_at is not None and row.failed_at is None


@pytest.mark.parametrize(
    "kind", ["golden_hour", "water", "overtake", "overtake_close", "sunday_bulletin"]
)
@pytest.mark.parametrize(
    "broken",
    [
        {"slot": None, "due_at": None},
        {"due_at": "soon"},
        {"due_at": "2027-03-10T09:00:00"},
        {"user_id": "x"},
        {"slot": None},
    ],
    ids=["missing-fields", "bad-due", "naive-due", "bad-user", "no-slot"],
)
def test_malformed_reminders_are_dropped_not_retried(
    sessions, user, fake_bot, make_dispatcher, at_half_past_ten_rome, kind, broken
):
    payload = reminder(kind, user, "2027-03-10", GOLDEN_DUE) | broken
    payload = {k: v for k, v in payload.items() if v is not None}
    outbox_id = add_row(sessions, kind, payload)

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    assert fake_bot.sent == []
    row = get(sessions, outbox_id)
    assert row.sent_at is not None and row.attempts == 1


@pytest.mark.parametrize(
    "change",
    [
        {"golden_hour": False},
        {"dm_blocked_at": GOLDEN_DUE},
    ],
    ids=["switched-off", "blocked"],
)
def test_the_switches_and_the_block_are_read_again_at_send_time(
    sessions, user, fake_bot, make_dispatcher, at_half_past_ten_rome, change
):
    with sessions() as session:
        session.add(ReminderPref(user_id=user, **change))
        session.commit()
    outbox_id = golden(sessions, user)

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    assert fake_bot.sent == [] and get(sessions, outbox_id).sent_at is not None


def test_a_user_who_left_the_group_or_does_not_exist_gets_nothing(
    sessions, user, fake_bot, make_dispatcher, at_half_past_ten_rome
):
    with sessions() as session:
        session.get(AppUser, user).is_member = False
        session.commit()
    first = golden(sessions, user)
    second = golden(sessions, user + 99)

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    assert fake_bot.sent == []
    assert get(sessions, first).sent_at is not None and get(sessions, second).sent_at is not None


# Telegram refusals


def forbidden() -> TelegramForbiddenError:
    return TelegramForbiddenError(SEND, "Forbidden: bot was blocked by the user")


def chat_not_found() -> TelegramBadRequest:
    return TelegramBadRequest(SEND, "Bad Request: chat not found")


@pytest.mark.parametrize("refusal", [forbidden, chat_not_found], ids=["blocked", "never-started"])
def test_a_refusal_marks_the_user_unreachable_and_the_row_done_without_retry(
    sessions, user, fake_bot, make_dispatcher, at_half_past_ten_rome, refusal, loud_logs
):
    fake_bot.send_errors.append(refusal())
    outbox_id = golden(sessions, user)

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    stored = pref(sessions, user)
    assert stored is not None and stored.dm_blocked_at == at_half_past_ten_rome.now
    assert (stored.golden_hour, stored.water, stored.overtake, stored.sunday_bulletin) == (
        True,
        True,
        True,
        False,
    )
    row = get(sessions, outbox_id)
    assert row.sent_at is not None and row.failed_at is None
    assert fake_bot.calls == 1
    assert f"outbox id={outbox_id} kind=golden_hour refused" in loud_logs.text
    assert str(TELEGRAM_ID) not in loud_logs.text and "Mario" not in loud_logs.text

    run(dispatcher(make_dispatcher, fake_bot).run_once())
    assert fake_bot.calls == 1


def test_a_refusal_keeps_the_switches_the_user_already_chose(
    sessions, user, fake_bot, make_dispatcher, at_half_past_ten_rome
):
    with sessions() as session:
        session.add(ReminderPref(user_id=user, water=False, sunday_bulletin=True))
        session.commit()
    fake_bot.send_errors.append(forbidden())
    golden(sessions, user)

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    stored = pref(sessions, user)
    assert stored.dm_blocked_at is not None and stored.water is False
    assert stored.sunday_bulletin is True


def test_once_blocked_the_next_reminders_are_not_even_tried(
    sessions, user, fake_bot, make_dispatcher, at_half_past_ten_rome
):
    fake_bot.send_errors.append(forbidden())
    golden(sessions, user)
    second = golden(sessions, user, slot="2027-03-10")
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    assert fake_bot.calls == 1
    assert get(sessions, second).sent_at is not None


def test_other_telegram_errors_on_a_dm_are_retried_as_before(
    sessions, user, fake_bot, make_dispatcher, at_half_past_ten_rome
):
    fake_bot.send_errors.append(TelegramNetworkError(SEND, "boom"))
    outbox_id = golden(sessions, user)
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    row = get(sessions, outbox_id)
    assert row.sent_at is None and row.next_attempt_at is not None
    assert pref(sessions, user) is None

    fake_bot.send_errors.append(TelegramBadRequest(SEND, "Bad Request: can't parse entities"))
    other = golden(sessions, user, slot="2027-03-11", due=GOLDEN_DUE + dt.timedelta(days=1))
    at_half_past_ten_rome.now += dt.timedelta(hours=24)
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    assert pref(sessions, user) is None and get(sessions, other).sent_at is None


def test_a_429_on_a_dm_defers_only_that_row_and_the_rest_of_the_batch_goes_out(
    sessions, user, fake_bot, make_dispatcher, at_half_past_ten_rome
):
    others = [other_user(sessions, n=n) for n in (1, 2)]
    ids = [golden(sessions, uid) for uid in (user, *others)]
    fake_bot.send_errors.append(TelegramRetryAfter(SEND, "Too Many Requests", 30))

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    deferred, *sent = [get(sessions, i) for i in ids]
    assert fake_bot.calls == 3 and len(fake_bot.sent) == 2
    assert deferred.sent_at is None and deferred.attempts == 0
    assert deferred.next_attempt_at == at_half_past_ten_rome.now + dt.timedelta(seconds=30)
    assert all(r.sent_at is not None for r in sent)
    assert pref(sessions, user) is None


def test_a_429_on_a_dm_is_capped_and_never_spends_an_attempt(
    sessions, user, fake_bot, make_dispatcher, at_half_past_ten_rome
):
    outbox_id = golden(sessions, user)
    fake_bot.send_errors.append(TelegramRetryAfter(SEND, "Too Many Requests", 10**7))

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    state = get(sessions, outbox_id)
    assert state.attempts == 0 and state.failed_at is None
    assert state.next_attempt_at == at_half_past_ten_rome.now + dt.timedelta(hours=1)


def test_a_refusal_from_the_group_is_not_a_blocked_user(
    sessions, user, fake_bot, make_dispatcher, clock
):
    fake_bot.send_errors.append(forbidden())
    add_entry(sessions, user)
    run(make_dispatcher(fake_bot).run_once())
    assert pref(sessions, user) is None
    with sessions() as session:
        created = session.scalars(select(Outbox).where(Outbox.kind == "entry_created")).one()
        assert created.sent_at is None and created.attempts == 1


# overtakes


def other_user(sessions, **fields) -> int:
    return add_user(sessions, telegram_id=7000 + fields.pop("n", 1), **fields)


def test_the_overtake_dm_names_the_author_the_new_rank_and_the_gap(
    sessions, user, fake_bot, make_dispatcher, clock
):
    author = other_user(sessions, first_name="Luigi", username="luigi")
    outbox_id = add_row(
        sessions,
        "overtake",
        reminder("overtake", user, "2027-03-10:x", NOW, actor_user_id=author, rank=3, gap_g=350),
    )

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    [sent] = fake_bot.sent
    assert sent.chat_id == TELEGRAM_ID
    assert sent.text == "<b>Luigi</b> ti ha appena superato: ora sei 3° a 0,35 kg."
    assert get(sessions, outbox_id).sent_at is not None


def test_an_overtake_whose_entry_was_deleted_since_is_not_sent(
    sessions, user, fake_bot, make_dispatcher, clock
):
    author = other_user(sessions, first_name="Luigi")
    entry_id = add_entry(sessions, author, now=NOW - dt.timedelta(minutes=5))
    kept_id = add_entry(sessions, author, now=NOW - dt.timedelta(minutes=4))
    with sessions() as session:
        entry = session.get(PoopEntry, entry_id)
        entry.deleted_at, entry.deleted_by = NOW, "user"
        session.commit()
    for kind in ("overtake", "overtake_close"):
        for caused_by in (entry_id, kept_id):
            add_row(
                sessions,
                kind,
                reminder(
                    kind,
                    user,
                    f"2027-03-10:{caused_by}",
                    NOW,
                    actor_user_id=author,
                    entry_id=caused_by,
                    rank=2,
                    gap_g=10,
                ),
            )

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    assert [m.chat_id for m in fake_bot.sent].count(TELEGRAM_ID) == 2
    with sessions() as session:
        rows = session.scalars(
            select(Outbox).where(Outbox.kind.in_(("overtake", "overtake_close")))
        ).all()
        assert all(r.sent_at is not None for r in rows)


def test_an_overtake_queued_before_rows_carried_the_entry_is_still_sent(
    sessions, user, fake_bot, make_dispatcher, clock
):
    author = other_user(sessions, first_name="Luigi")
    add_row(
        sessions,
        "overtake",
        reminder("overtake", user, "2027-03-10:x", NOW, actor_user_id=author, rank=2, gap_g=10),
    )
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    assert len(fake_bot.sent) == 1


def test_the_close_dm_names_the_author_and_the_gap(
    sessions, user, fake_bot, make_dispatcher, clock
):
    author = other_user(sessions, first_name=None, username="gigi")
    add_row(
        sessions,
        "overtake_close",
        reminder(
            "overtake_close", user, "2027-03-10:x", NOW, actor_user_id=author, rank=1, gap_g=1200
        ),
    )
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    assert fake_bot.sent[0].text == "<b>@gigi</b> è a 1,2 kg da te. Occhio al sorpasso."


def test_an_author_name_is_escaped_in_the_dm(sessions, user, fake_bot, make_dispatcher, clock):
    author = other_user(sessions, first_name="<a href='x'>Evil</a> & Co")
    add_row(
        sessions,
        "overtake",
        reminder("overtake", user, "2027-03-10:x", NOW, actor_user_id=author, rank=2, gap_g=1),
    )
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    text = fake_bot.sent[0].text
    assert "<a " not in text and "&lt;a href='x'&gt;Evil&lt;/a&gt; &amp; Co" in text
    assert "a 0,001 kg" in text


def test_an_overtake_that_was_switched_off_since_is_not_sent(
    sessions, user, fake_bot, make_dispatcher, clock
):
    author = other_user(sessions, first_name="Luigi")
    with sessions() as session:
        session.add(ReminderPref(user_id=user, overtake=False))
        session.commit()
    for kind in ("overtake", "overtake_close"):
        add_row(
            sessions,
            kind,
            reminder(kind, user, "2027-03-10:x", NOW, actor_user_id=author, rank=2, gap_g=10),
        )
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    assert fake_bot.sent == []


def test_an_overtake_created_at_night_waits_for_the_morning_end_to_end(
    sessions, user, fake_bot, make_dispatcher, clock
):
    rival = user
    author = other_user(sessions, first_name="Luigi")
    night = dt.datetime(2027, 3, 10, 22, 0, tzinfo=UTC)
    add_entry(sessions, rival, now=night, size="boss")
    add_entry(sessions, rival, now=night + dt.timedelta(minutes=1), size="boss")
    add_entry(sessions, author, now=night + dt.timedelta(minutes=2), size="boss")
    add_entry(sessions, author, now=night + dt.timedelta(minutes=3), size="boss")
    add_entry(sessions, author, now=night + dt.timedelta(minutes=4), size="boss")
    dm = dispatcher(make_dispatcher, fake_bot)

    clock.now = night + dt.timedelta(minutes=5)
    run(dm.run_once())
    assert [m.chat_id for m in fake_bot.sent if m.chat_id == TELEGRAM_ID] == []

    clock.now = dt.datetime(2027, 3, 11, 6, 59, tzinfo=UTC)
    run(dm.run_once())
    assert [m for m in fake_bot.sent if m.chat_id == TELEGRAM_ID] == []

    clock.now = dt.datetime(2027, 3, 11, 7, 0, tzinfo=UTC)
    run(dm.run_once())
    [dm_sent] = [m for m in fake_bot.sent if m.chat_id == TELEGRAM_ID]
    assert dm_sent.text == "<b>Luigi</b> ti ha appena superato: ora sei 2° a 0,35 kg."


def test_an_overtake_is_dropped_when_the_dispatcher_was_down_past_its_hour(
    sessions, user, fake_bot, make_dispatcher, clock
):
    author = other_user(sessions, first_name="Luigi")
    outbox_id = add_row(
        sessions,
        "overtake",
        reminder("overtake", user, "2027-03-10:x", NOW, actor_user_id=author, rank=2, gap_g=10),
    )
    clock.now = NOW + dt.timedelta(hours=2)
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    assert fake_bot.sent == [] and get(sessions, outbox_id).sent_at is not None


# sunday bulletin


def bulletin_payload(user_id: int, **extra) -> dict[str, Any]:
    return reminder(
        "sunday_bulletin",
        user_id,
        "2027-03-08",
        NOW,
        **{
            "week_from": "2027-03-08",
            "week_to": "2027-03-14",
            "entries": 9,
            "active_days": 6,
            "score": 72,
            "peak_hour": 7,
            "challenge": {"team": "Mattinieri", "lead": 12, "trail": 9},
        }
        | extra,
    )


def test_the_sunday_bulletin_reads_like_the_spec(sessions, user, fake_bot, make_dispatcher, clock):
    with sessions() as session:
        session.add(ReminderPref(user_id=user, sunday_bulletin=True))
        session.commit()
    add_row(sessions, "sunday_bulletin", bulletin_payload(user))

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    [sent] = fake_bot.sent
    assert sent.chat_id == TELEGRAM_ID
    assert sent.text == (
        "Bollettino della settimana 8–14 mar: 9 sedute in 6 giorni su 7, "
        "regolarità 72/100, picco alle 7:00. Sfida: Squadra Mattinieri 12–9."
    )


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        (
            {"score": None, "peak_hour": None, "challenge": None, "entries": 1, "active_days": 1},
            "Bollettino della settimana 8–14 mar: 1 seduta in 1 giorno su 7, "
            "regolarità: ancora presto.",
        ),
        (
            {"challenge": {"team": None, "lead": 5, "trail": 5}},
            "Bollettino della settimana 8–14 mar: 9 sedute in 6 giorni su 7, "
            "regolarità 72/100, picco alle 7:00. Sfida: pari 5–5.",
        ),
        (
            {
                "week_from": "2027-03-29",
                "week_to": "2027-04-04",
                "challenge": {"team": "<b>X</b>", "lead": 1, "trail": 0},
            },
            "Bollettino della settimana 29 mar – 4 apr: 9 sedute in 6 giorni su 7, "
            "regolarità 72/100, picco alle 7:00. Sfida: Squadra &lt;b&gt;X&lt;/b&gt; 1–0.",
        ),
    ],
    ids=["early-week", "draw", "month-change-and-escaping"],
)
def test_the_sunday_bulletin_variants(
    sessions, user, fake_bot, make_dispatcher, clock, extra, expected
):
    with sessions() as session:
        session.add(ReminderPref(user_id=user, sunday_bulletin=True))
        session.commit()
    add_row(sessions, "sunday_bulletin", bulletin_payload(user, **extra))
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    assert fake_bot.sent[0].text == expected


def test_a_bulletin_the_user_did_not_opt_into_is_never_sent(
    sessions, user, fake_bot, make_dispatcher, clock
):
    add_row(sessions, "sunday_bulletin", bulletin_payload(user))
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    assert fake_bot.sent == []


# challenge messages for the group

CHALLENGE = {
    "season_year": 2027,
    "week_start": "2027-03-08",
    "week_end": "2027-03-14",
    "team_a": "Mattinieri",
    "team_b": "Nottambuli",
    "score_a": 14,
    "score_b": 11,
    "winner": "a",
}


def test_the_challenge_start_is_announced_in_the_group(sessions, fake_bot, make_dispatcher, clock):
    outbox_id = add_row(
        sessions, "challenge_started", CHALLENGE | {"score_a": None, "winner": None}
    )
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    [sent] = fake_bot.sent
    assert sent.chat_id == GROUP_ID and sent.reply_markup is None
    assert sent.text == (
        "Nuova sfida: Squadra Mattinieri contro Squadra Nottambuli. "
        "Vince chi registra più log fuori dalla propria fascia oraria. Finisce domenica."
    )
    assert get(sessions, outbox_id).sent_at is not None


@pytest.mark.parametrize(
    ("override", "expected"),
    [
        ({}, "Sfida chiusa: vince Squadra Mattinieri 14 a 11."),
        (
            {"winner": "b", "score_a": 9, "score_b": 12},
            "Sfida chiusa: vince Squadra Nottambuli 12 a 9.",
        ),
        ({"winner": "draw", "score_a": 10, "score_b": 10}, "Sfida chiusa: pareggio 10 a 10."),
        ({"team_a": "Squadra Mattinieri"}, "Sfida chiusa: vince Squadra Mattinieri 14 a 11."),
        (
            {"team_a": "<script>alert(1)</script> & co"},
            "Sfida chiusa: vince Squadra &lt;script&gt;alert(1)&lt;/script&gt; &amp; co 14 a 11.",
        ),
    ],
    ids=["a-wins", "b-wins", "draw", "already-prefixed", "escaped"],
)
def test_the_challenge_result_is_announced_in_the_group(
    sessions, fake_bot, make_dispatcher, clock, override, expected
):
    add_row(sessions, "challenge_closed", CHALLENGE | override)
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    [sent] = fake_bot.sent
    assert sent.chat_id == GROUP_ID and sent.text == expected and sent.parse_mode == "HTML"


@pytest.mark.parametrize(
    "override",
    [{"winner": None}, {"winner": "c"}, {"score_a": "14"}, {"score_b": None}, {"score_a": True}],
)
def test_a_closed_challenge_with_a_garbled_result_says_nothing(
    sessions, fake_bot, make_dispatcher, clock, override
):
    outbox_id = add_row(sessions, "challenge_closed", CHALLENGE | override)
    run(dispatcher(make_dispatcher, fake_bot).run_once())
    assert fake_bot.sent == [] and get(sessions, outbox_id).sent_at is not None


def test_a_challenge_message_held_for_nine_waits_for_nine(
    sessions, fake_bot, make_dispatcher, clock
):
    nine = dt.datetime(2027, 3, 15, 8, 0, tzinfo=UTC)
    add_row(sessions, "challenge_started", CHALLENGE, next_attempt_at=nine)
    dm = dispatcher(make_dispatcher, fake_bot)
    clock.now = nine - dt.timedelta(minutes=1)
    assert run(dm.run_once()) == 0 and fake_bot.sent == []
    clock.now = nine
    run(dm.run_once())
    assert len(fake_bot.sent) == 1 and fake_bot.sent[0].chat_id == GROUP_ID


def test_existing_group_sends_do_not_carry_a_markup_argument(
    sessions, user, fake_bot, make_dispatcher, clock
):
    add_entry(sessions, user)
    run(make_dispatcher(fake_bot).run_once())
    assert fake_bot.sent[0].chat_id == GROUP_ID and fake_bot.sent[0].reply_markup is None


def test_unknown_kinds_are_still_skipped(sessions, fake_bot, make_dispatcher, clock):
    outbox_id = add_row(sessions, "mystery", {"user_id": 1})
    run(make_dispatcher(fake_bot).run_once())
    assert fake_bot.sent == [] and get(sessions, outbox_id).sent_at is not None


# water is only ever a DM


@pytest.mark.parametrize("refusal", [forbidden, chat_not_found], ids=["blocked", "never-started"])
def test_water_for_a_user_who_refuses_dms_is_dropped_and_never_falls_back_to_the_group(
    sessions, user, fake_bot, make_dispatcher, clock, refusal
):
    clock.now = WATER_DUE + dt.timedelta(minutes=1)
    fake_bot.send_errors.append(refusal())
    first = water(sessions, user)

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    assert fake_bot.sent == [] and fake_bot.calls == 1
    assert get(sessions, first).sent_at is not None
    assert pref(sessions, user).dm_blocked_at == clock.now

    second = water(sessions, user, slot="2027-03-10T17", due=WATER_DUE + dt.timedelta(minutes=2))
    run(dispatcher(make_dispatcher, fake_bot).run_once())

    assert fake_bot.sent == [] and fake_bot.calls == 1
    assert get(sessions, second).sent_at is not None


def test_water_for_a_user_with_a_blocked_dm_is_not_sent_anywhere(
    sessions, user, fake_bot, make_dispatcher, clock
):
    clock.now = WATER_DUE + dt.timedelta(minutes=1)
    with sessions() as session:
        session.add(ReminderPref(user_id=user, dm_blocked_at=WATER_DUE))
        session.commit()
    outbox_id = water(sessions, user)

    run(dispatcher(make_dispatcher, fake_bot).run_once())

    assert fake_bot.sent == [] and fake_bot.calls == 0
    assert get(sessions, outbox_id).sent_at is not None
