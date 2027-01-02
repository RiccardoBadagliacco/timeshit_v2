import asyncio
import datetime as dt
from collections.abc import Callable

import pytest
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError, TelegramRetryAfter
from aiogram.methods import DeleteMessage, SendMessage
from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.bot.dispatcher import (
    LEASE_MARGIN_S,
    REQUEST_TIMEOUT_S,
    Claimed,
    DispatcherConfig,
    OutboxDispatcher,
    Wait,
)
from app.models import BotMessage, Outbox
from tests.bot.conftest import GROUP_ID, NOW, FakeBot, add_entry, add_user, remove_entry

Sessions = Callable[[], Session]

SEND = SendMessage(chat_id=GROUP_ID, text="x")


def retry_after(seconds: int) -> TelegramRetryAfter:
    return TelegramRetryAfter(SEND, "Too Many Requests", seconds)


def network_error() -> TelegramNetworkError:
    return TelegramNetworkError(SEND, "boom")


def bad_request(description: str) -> TelegramBadRequest:
    return TelegramBadRequest(DeleteMessage(chat_id=GROUP_ID, message_id=1), description)


def add_outbox(sessions: Sessions, kind: str, payload: dict) -> int:
    with sessions() as session:
        row = Outbox(kind=kind, payload=payload)
        session.add(row)
        session.commit()
        return row.id


def row(sessions: Sessions, outbox_id: int) -> Outbox:
    with sessions() as session:
        found = session.get(Outbox, outbox_id)
        assert found is not None
        return found


def outbox_ids(sessions: Sessions, kind: str) -> list[int]:
    with sessions() as session:
        return list(
            session.scalars(select(Outbox.id).where(Outbox.kind == kind).order_by(Outbox.id))
        )


def stored_messages(sessions: Sessions) -> list[tuple[int, int, int]]:
    with sessions() as session:
        return [
            (m.entry_id, m.chat_id, m.message_id)
            for m in session.scalars(select(BotMessage).order_by(BotMessage.entry_id))
        ]


def run(coro):
    return asyncio.run(coro)


def test_entry_created_is_announced_to_the_group_in_html_and_remembered(
    sessions, fake_bot, make_dispatcher
):
    user_id = add_user(sessions, first_name="Mario")
    entry_id = add_entry(sessions, user_id, note="che sollievo", lat=45.46, lng=9.19)

    assert run(make_dispatcher(fake_bot).run_once()) >= 1

    [sent] = [m for m in fake_bot.sent if "flushato" in m.text]
    assert sent.chat_id == GROUP_ID
    assert sent.parse_mode == ParseMode.HTML
    assert sent.text.startswith(
        "💩 <b>Mario</b> ha appena flushato: 💩 Normale · 🔶 Media · 🏢 Lavoro"
    )
    assert '— "che sollievo"' in sent.text and "XP)" in sent.text
    assert stored_messages(sessions) == [(entry_id, GROUP_ID, sent.message_id)]
    [created_id] = outbox_ids(sessions, "entry_created")
    assert row(sessions, created_id).sent_at is not None


def test_with_the_entry_feed_off_a_log_is_consumed_without_a_group_message(
    sessions, fake_bot, make_dispatcher
):
    user_id = add_user(sessions)
    entry_id = add_entry(sessions, user_id)
    dispatcher = make_dispatcher(fake_bot, entry_feed=False)

    run(dispatcher.run_once())
    remove_entry(sessions, user_id, entry_id)
    run(dispatcher.run_once())

    assert [m for m in fake_bot.sent if "flushato" in m.text] == []
    assert fake_bot.deleted == []
    assert stored_messages(sessions) == []
    for outbox_id in outbox_ids(sessions, "entry_created") + outbox_ids(sessions, "entry_deleted"):
        assert row(sessions, outbox_id).sent_at is not None


def test_name_falls_back_to_the_username_and_is_escaped(sessions, fake_bot, make_dispatcher):
    user_id = add_user(sessions, first_name=None, username="mario_rossi")
    add_entry(sessions, user_id)
    run(make_dispatcher(fake_bot).run_once())
    assert "<b>@mario_rossi</b>" in fake_bot.sent[0].text

    hostile = add_user(
        sessions, telegram_id=99, first_name="<a href='x'>Mallory</a>", username=None
    )
    add_entry(sessions, hostile, now=NOW + dt.timedelta(hours=1))
    run(make_dispatcher(fake_bot).run_once())
    last = [m for m in fake_bot.sent if "flushato" in m.text][-1].text
    assert "<a " not in last and "&lt;a href=&#x27;x&#x27;&gt;" not in last
    assert "&lt;a href='x'&gt;Mallory&lt;/a&gt;" in last


def test_a_payload_with_the_name_needs_no_lookup(sessions, fake_bot, make_dispatcher):
    add_outbox(
        sessions,
        "entry_created",
        {
            "first_name": "Zed",
            "consistency": "dura",
            "size": "boss",
            "location": "casa",
            "season_year": 2027,
        },
    )
    run(make_dispatcher(fake_bot).run_once())
    assert fake_bot.sent[0].text.startswith("💩 <b>Zed</b> ha appena flushato: 🪨 Dura · 🟤 Boss")
    assert stored_messages(sessions) == []


def test_private_notes_and_coordinates_are_never_published(
    sessions, fake_bot, make_dispatcher, loud_logs
):
    user_id = add_user(sessions)
    add_entry(
        sessions,
        user_id,
        note="solo per me",
        note_private=True,
        lat=45.4642,
        lng=9.1900,
        accuracy=12,
    )
    run(make_dispatcher(fake_bot).run_once())

    published = " ".join(m.text for m in fake_bot.sent) + loud_logs.text
    for secret in ("solo per me", "45.46", "9.19", "lat", "lng"):
        assert secret not in published
    [created] = [m for m in fake_bot.sent if "flushato" in m.text]
    assert "—" not in created.text


def test_a_note_in_the_payload_is_dropped_when_the_entry_is_private(
    sessions, fake_bot, make_dispatcher
):
    user_id = add_user(sessions)
    add_entry(sessions, user_id, note="privata", note_private=True)
    with sessions() as session:
        created = session.scalars(select(Outbox).where(Outbox.kind == "entry_created")).one()
        created.payload = {**created.payload, "note": "privata", "lat": 1.5}
        session.commit()
    run(make_dispatcher(fake_bot).run_once())
    assert "privata" not in fake_bot.sent[0].text


def test_logs_carry_no_message_text(sessions, fake_bot, make_dispatcher, loud_logs):
    user_id = add_user(sessions, first_name="Nome-Segreto")
    add_entry(sessions, user_id, note="nota-pubblica")
    fake_bot.send_errors.append(network_error())
    dispatcher = make_dispatcher(fake_bot)
    run(dispatcher.run_once())
    run(dispatcher.run_once())
    assert "outbox id=" in loud_logs.text
    for fragment in ("nota-pubblica", "Nome-Segreto", "flushato"):
        assert fragment not in loud_logs.text


def test_visible_trophy_shows_its_title(sessions, fake_bot, make_dispatcher):
    user_id = add_user(sessions)
    add_outbox(
        sessions,
        "achievement_unlocked",
        {
            "user_id": user_id,
            "season_year": 2027,
            "code": "first",
            "title": "Prima Cacca",
            "emoji": "💩",
        },
    )
    run(make_dispatcher(fake_bot).run_once())
    assert fake_bot.sent[0].text == "🏆 <b>Mario</b> ha sbloccato 💩 Prima Cacca"


@pytest.mark.parametrize(
    "extra",
    [
        {"code": "holiday_natale"},
        {"code": "not_in_the_catalog"},
        {"code": "first", "hidden": True},
        {"code": "first", "season_year": 1999},
    ],
)
def test_hidden_or_unverifiable_trophy_is_announced_as_a_secret(
    sessions, fake_bot, make_dispatcher, extra
):
    user_id = add_user(sessions)
    payload = {
        "user_id": user_id,
        "season_year": 2027,
        "title": "Titolo Rivelatore",
        "emoji": "🎄",
    } | extra
    add_outbox(sessions, "achievement_unlocked", payload)
    run(make_dispatcher(fake_bot).run_once())
    assert fake_bot.sent[0].text == "🏆 <b>Mario</b> ha sbloccato un trofeo segreto 🤫"


def test_real_unlock_flows_through_from_the_service(sessions, fake_bot, make_dispatcher):
    user_id = add_user(sessions)
    add_entry(sessions, user_id)
    run(make_dispatcher(fake_bot).run_once())
    texts = [m.text for m in fake_bot.sent]
    assert any("flushato" in t for t in texts)
    assert any("ha sbloccato" in t and "Prima Cacca" in t for t in texts)


def unlock_for(sessions: Sessions, entry_id: int | None, user_id: int) -> int:
    with sessions() as session:
        session.execute(text("DELETE FROM outbox"))
        session.commit()
    payload = {
        "user_id": user_id,
        "season_year": 2027,
        "code": "first",
        "title": "Prima Cacca",
        "emoji": "🥇",
        "entry_id": entry_id,
    }
    return add_outbox(sessions, "achievement_unlocked", payload)


def test_a_trophy_earned_by_a_deleted_entry_is_not_announced(sessions, fake_bot, make_dispatcher):
    user_id = add_user(sessions)
    entry_id = add_entry(sessions, user_id)
    remove_entry(sessions, user_id, entry_id)
    outbox_id = unlock_for(sessions, entry_id, user_id)

    run(make_dispatcher(fake_bot).run_once())

    assert fake_bot.sent == []
    final = row(sessions, outbox_id)
    assert final.sent_at is not None and final.failed_at is None


def test_a_trophy_earned_by_a_missing_entry_is_not_announced(sessions, fake_bot, make_dispatcher):
    user_id = add_user(sessions)
    outbox_id = unlock_for(sessions, 987_654, user_id)
    run(make_dispatcher(fake_bot).run_once())
    assert fake_bot.sent == [] and row(sessions, outbox_id).sent_at is not None


@pytest.mark.parametrize("with_entry", [True, False])
def test_a_trophy_of_a_live_entry_or_of_no_entry_is_announced(
    sessions, fake_bot, make_dispatcher, with_entry
):
    user_id = add_user(sessions)
    entry_id = add_entry(sessions, user_id) if with_entry else None
    unlock_for(sessions, entry_id, user_id)
    run(make_dispatcher(fake_bot).run_once())
    [message] = fake_bot.sent
    assert "Prima Cacca" in message.text


def test_a_sent_row_is_never_sent_again(sessions, fake_bot, make_dispatcher, clock):
    user_id = add_user(sessions)
    add_entry(sessions, user_id)
    dispatcher = make_dispatcher(fake_bot)
    run(dispatcher.run_once())
    sent_once = len(fake_bot.sent)
    clock.advance(86400)
    assert run(dispatcher.run_once()) == 0
    assert len(fake_bot.sent) == sent_once


def test_an_already_stored_announcement_is_not_posted_twice(sessions, fake_bot, make_dispatcher):
    user_id = add_user(sessions)
    entry_id = add_entry(sessions, user_id)
    with sessions() as session:
        session.add(
            BotMessage(
                outbox_kind="entry_created", entry_id=entry_id, chat_id=GROUP_ID, message_id=1
            )
        )
        session.commit()
    run(make_dispatcher(fake_bot).run_once())
    assert [m for m in fake_bot.sent if "flushato" in m.text] == []
    [created_id] = outbox_ids(sessions, "entry_created")
    assert row(sessions, created_id).sent_at is not None


def test_a_deleted_entry_is_not_announced_at_all(sessions, fake_bot, make_dispatcher):
    user_id = add_user(sessions)
    entry_id = add_entry(sessions, user_id)
    remove_entry(sessions, user_id, entry_id)
    run(make_dispatcher(fake_bot).run_once())
    assert [m for m in fake_bot.sent if "flushato" in m.text] == []
    assert fake_bot.deleted == []
    for outbox_id in outbox_ids(sessions, "entry_created") + outbox_ids(sessions, "entry_deleted"):
        assert row(sessions, outbox_id).sent_at is not None


def test_entry_deleted_removes_the_stored_group_message(sessions, fake_bot, make_dispatcher):
    user_id = add_user(sessions)
    entry_id = add_entry(sessions, user_id)
    dispatcher = make_dispatcher(fake_bot)
    run(dispatcher.run_once())
    [announcement] = [m for m in fake_bot.sent if "flushato" in m.text]

    remove_entry(sessions, user_id, entry_id)
    run(dispatcher.run_once())

    assert fake_bot.deleted == [(GROUP_ID, announcement.message_id)]
    assert stored_messages(sessions) == []
    [deleted_id] = outbox_ids(sessions, "entry_deleted")
    assert row(sessions, deleted_id).sent_at is not None


def test_entry_deleted_without_a_stored_message_does_nothing(sessions, fake_bot, make_dispatcher):
    add_outbox(sessions, "entry_deleted", {"entry_id": 424242, "user_id": 1})
    run(make_dispatcher(fake_bot).run_once())
    assert fake_bot.deleted == [] and fake_bot.sent == []
    assert row(sessions, outbox_ids(sessions, "entry_deleted")[0]).sent_at is not None


def test_a_retraction_that_arrives_before_the_announcement_waits_for_it(
    sessions, fake_bot, make_dispatcher
):
    user_id = add_user(sessions)
    entry_id = add_entry(sessions, user_id)
    remove_entry(sessions, user_id, entry_id)
    [created_id] = outbox_ids(sessions, "entry_created")
    [deleted_id] = outbox_ids(sessions, "entry_deleted")
    dispatcher = make_dispatcher(fake_bot)

    plan = dispatcher._prepare(Claimed(deleted_id, "entry_deleted", {"entry_id": entry_id}, 1))
    assert isinstance(plan, Wait)

    with sessions() as session:
        session.add(
            BotMessage(
                outbox_kind="entry_created", entry_id=entry_id, chat_id=GROUP_ID, message_id=77
            )
        )
        session.execute(text("UPDATE outbox SET sent_at = now() WHERE id = :i"), {"i": created_id})
        session.commit()
    plan = dispatcher._prepare(Claimed(deleted_id, "entry_deleted", {"entry_id": entry_id}, 1))
    assert (plan.chat_id, plan.message_id) == (GROUP_ID, 77)


def test_a_deferred_retraction_is_released_without_spending_an_attempt(
    sessions, fake_bot, make_dispatcher, clock
):
    user_id = add_user(sessions)
    entry_id = add_entry(sessions, user_id)
    remove_entry(sessions, user_id, entry_id)
    [created_id] = outbox_ids(sessions, "entry_created")
    [deleted_id] = outbox_ids(sessions, "entry_deleted")
    with sessions() as session:
        session.execute(
            text("UPDATE outbox SET next_attempt_at = :t WHERE id = :i"),
            {"t": clock.now + dt.timedelta(hours=1), "i": created_id},
        )
        session.commit()
    dispatcher = make_dispatcher(fake_bot)

    run(dispatcher.run_once())

    state = row(sessions, deleted_id)
    assert state.sent_at is None and state.attempts == 0
    assert state.next_attempt_at == clock.now + dt.timedelta(seconds=dispatcher._cfg.defer_s)
    assert fake_bot.deleted == []


def test_deleting_a_message_that_is_already_gone_counts_as_done(
    sessions, fake_bot, make_dispatcher
):
    user_id = add_user(sessions)
    entry_id = add_entry(sessions, user_id)
    dispatcher = make_dispatcher(fake_bot)
    run(dispatcher.run_once())
    remove_entry(sessions, user_id, entry_id)
    fake_bot.delete_errors.append(bad_request("Bad Request: message to delete not found"))
    run(dispatcher.run_once())
    [deleted_id] = outbox_ids(sessions, "entry_deleted")
    assert row(sessions, deleted_id).sent_at is not None
    assert stored_messages(sessions) == []


def test_another_delete_error_is_retried(sessions, fake_bot, make_dispatcher, clock):
    user_id = add_user(sessions)
    entry_id = add_entry(sessions, user_id)
    dispatcher = make_dispatcher(fake_bot)
    run(dispatcher.run_once())
    remove_entry(sessions, user_id, entry_id)
    fake_bot.delete_errors.append(bad_request("Bad Request: chat not found"))
    run(dispatcher.run_once())
    [deleted_id] = outbox_ids(sessions, "entry_deleted")
    state = row(sessions, deleted_id)
    assert state.sent_at is None and state.attempts == 1
    assert len(stored_messages(sessions)) == 1

    clock.advance(3600)
    run(dispatcher.run_once())
    assert row(sessions, deleted_id).sent_at is not None and stored_messages(sessions) == []


def test_unknown_kinds_are_marked_sent_and_only_the_kind_is_logged(
    sessions, fake_bot, make_dispatcher, loud_logs
):
    outbox_id = add_outbox(sessions, "mystery_event", {"token": "s3cret-value", "text": "ciao"})
    run(make_dispatcher(fake_bot).run_once())
    assert fake_bot.sent == [] and fake_bot.deleted == []
    assert row(sessions, outbox_id).sent_at is not None
    assert "mystery_event" in loud_logs.text
    assert "s3cret-value" not in loud_logs.text and "ciao" not in loud_logs.text


def test_sent_at_is_set_only_after_telegram_accepts(sessions, fake_bot, make_dispatcher, clock):
    user_id = add_user(sessions)
    add_entry(sessions, user_id)
    [created_id] = outbox_ids(sessions, "entry_created")
    fake_bot.send_errors.append(network_error())
    dispatcher = make_dispatcher(fake_bot)

    run(dispatcher.run_once())

    state = row(sessions, created_id)
    assert state.sent_at is None and state.attempts == 1
    assert state.next_attempt_at == clock.now + dt.timedelta(seconds=dispatcher._cfg.backoff_base_s)
    assert stored_messages(sessions) == []


def test_failed_rows_back_off_exponentially_then_succeed(
    sessions, fake_bot, make_dispatcher, clock
):
    add_outbox(sessions, "mystery", {})
    outbox_id = add_outbox(
        sessions,
        "entry_created",
        {"first_name": "Zed", "consistency": "dura", "size": "boss", "location": "casa"},
    )
    fake_bot.send_errors.extend([network_error(), network_error()])
    dispatcher = make_dispatcher(fake_bot, backoff_base_s=10)

    run(dispatcher.run_once())
    assert row(sessions, outbox_id).next_attempt_at == clock.now + dt.timedelta(seconds=10)
    assert run(dispatcher.run_once()) == 0
    clock.advance(10)
    run(dispatcher.run_once())
    assert row(sessions, outbox_id).next_attempt_at == clock.now + dt.timedelta(seconds=20)
    clock.advance(20)
    run(dispatcher.run_once())

    final = row(sessions, outbox_id)
    assert final.sent_at is not None and final.attempts == 3 and len(fake_bot.sent) == 1


def test_telegram_429_is_retried_no_sooner_than_retry_after(
    sessions, fake_bot, make_dispatcher, clock
):
    outbox_id = add_outbox(
        sessions,
        "entry_created",
        {"first_name": "Zed", "consistency": "dura", "size": "boss", "location": "casa"},
    )
    fake_bot.send_errors.append(retry_after(42))
    dispatcher = make_dispatcher(fake_bot)

    run(dispatcher.run_once())
    assert row(sessions, outbox_id).next_attempt_at == clock.now + dt.timedelta(seconds=42)

    clock.advance(41)
    assert run(dispatcher.run_once()) == 0
    assert fake_bot.calls == 1
    clock.advance(1)
    run(dispatcher.run_once())
    assert len(fake_bot.sent) == 1 and row(sessions, outbox_id).sent_at is not None


def test_a_429_pauses_the_whole_batch_without_spending_any_attempt(
    sessions, fake_bot, make_dispatcher, clock
):
    ids = [
        add_outbox(
            sessions, "achievement_unlocked", {"user_id": 0, "code": "first", "title": f"T{i}"}
        )
        for i in range(3)
    ]
    fake_bot.send_errors.append(retry_after(30))

    run(make_dispatcher(fake_bot).run_once())

    states = [row(sessions, i) for i in ids]
    assert fake_bot.calls == 1
    assert [s.attempts for s in states] == [0, 0, 0]
    assert all(s.next_attempt_at == clock.now + dt.timedelta(seconds=30) for s in states)


def test_an_absurd_retry_after_is_capped(sessions, fake_bot, make_dispatcher, clock):
    outbox_id = add_outbox(sessions, "achievement_unlocked", {"user_id": 0, "code": "first"})
    fake_bot.send_errors.append(retry_after(10**7))
    run(make_dispatcher(fake_bot).run_once())
    assert row(sessions, outbox_id).next_attempt_at == clock.now + dt.timedelta(hours=1)


def test_a_row_is_parked_as_failed_after_n_attempts_and_kept(
    sessions, fake_bot, make_dispatcher, clock, loud_logs
):
    outbox_id = add_outbox(sessions, "achievement_unlocked", {"user_id": 0, "code": "first"})
    fake_bot.send_errors.extend(network_error() for _ in range(10))
    dispatcher = make_dispatcher(fake_bot, max_attempts=3)

    for _ in range(6):
        run(dispatcher.run_once())
        clock.advance(10_000)

    final = row(sessions, outbox_id)
    assert fake_bot.calls == 3
    assert final.attempts == 3 and final.sent_at is None
    assert final.failed_at == NOW + dt.timedelta(seconds=20_000)
    assert final.next_attempt_at is None and final.payload == {"user_id": 0, "code": "first"}
    assert "given up" in loud_logs.text


def test_a_429_never_counts_toward_the_limit(sessions, fake_bot, make_dispatcher, clock):
    outbox_id = add_outbox(sessions, "achievement_unlocked", {"user_id": 0, "code": "first"})
    fake_bot.send_errors.extend(retry_after(5) for _ in range(5))
    dispatcher = make_dispatcher(fake_bot, max_attempts=2)
    for _ in range(5):
        run(dispatcher.run_once())
        state = row(sessions, outbox_id)
        assert state.failed_at is None and state.attempts == 0
        assert state.next_attempt_at == clock.now + dt.timedelta(seconds=5)
        clock.advance(5)
    assert fake_bot.calls == 5
    run(dispatcher.run_once())
    final = row(sessions, outbox_id)
    assert final.sent_at is not None and final.attempts == 1 and len(fake_bot.sent) == 1


def test_a_429_does_not_hide_the_attempts_that_did_fail(sessions, fake_bot, make_dispatcher, clock):
    outbox_id = add_outbox(sessions, "achievement_unlocked", {"user_id": 0, "code": "first"})
    fake_bot.send_errors.extend([network_error(), retry_after(5), network_error()])
    dispatcher = make_dispatcher(fake_bot, max_attempts=2)
    for _ in range(3):
        run(dispatcher.run_once())
        clock.advance(10_000)
    state = row(sessions, outbox_id)
    assert fake_bot.calls == 3 and state.failed_at is not None and state.attempts == 2


def test_a_row_that_keeps_killing_its_worker_is_parked_without_another_send(
    sessions, fake_bot, make_dispatcher, clock
):
    outbox_id = add_outbox(sessions, "achievement_unlocked", {"user_id": 0, "code": "first"})
    with sessions() as session:
        session.execute(text("UPDATE outbox SET attempts = 3"))
        session.commit()
    run(make_dispatcher(fake_bot, max_attempts=3).run_once())
    assert fake_bot.calls == 0 and row(sessions, outbox_id).failed_at is not None


def test_a_claimed_row_is_leased_until_the_lease_runs_out(
    sessions, make_dispatcher, fake_bot, clock
):
    outbox_id = add_outbox(sessions, "mystery", {})
    dispatcher = make_dispatcher(fake_bot, lease_s=120)

    assert [c.id for c in dispatcher._claim()] == [outbox_id]
    assert dispatcher._claim() == []
    clock.advance(121)
    [again] = dispatcher._claim()
    assert again.id == outbox_id and again.attempts == 2


def test_rows_whose_lease_ran_out_mid_batch_are_left_for_the_next_claim(
    sessions, make_dispatcher, clock
):
    ids = [add_outbox(sessions, "mystery", {"n": i}) for i in range(3)]

    class SlowBot(FakeBot):
        async def send_message(self, chat_id, text, **kwargs):
            clock.advance(200)
            return await super().send_message(chat_id, text, **kwargs)

    bot = SlowBot()
    for i in ids:
        with sessions() as session:
            session.get(Outbox, i).kind = "achievement_unlocked"
            session.get(Outbox, i).payload = {"user_id": 0, "code": "first", "title": f"T{i}"}
            session.commit()
    dispatcher = make_dispatcher(bot, lease_s=120)

    run(dispatcher.run_once())
    assert len(bot.sent) == 1
    assert [row(sessions, i).sent_at is not None for i in ids] == [True, False, False]

    for _ in range(3):
        run(dispatcher.run_once())
    assert len(bot.sent) == 3


def slow_bot(clock, seconds: float) -> FakeBot:
    class SlowBot(FakeBot):
        async def send_message(self, chat_id, text, **kwargs):
            clock.advance(seconds)
            return await super().send_message(chat_id, text, **kwargs)

    return SlowBot()


def add_trophies(sessions: Sessions, count: int) -> list[int]:
    return [
        add_outbox(
            sessions, "achievement_unlocked", {"user_id": 0, "code": "first", "title": f"T{i}"}
        )
        for i in range(count)
    ]


def test_a_send_never_starts_without_the_request_timeout_and_a_margin_of_lease(
    sessions, make_dispatcher, clock
):
    needed = REQUEST_TIMEOUT_S + LEASE_MARGIN_S
    ids = add_trophies(sessions, 2)
    # After the first send, 120 - 100 = 20 s of lease are left: less than a request may take.
    bot = slow_bot(clock, 120 - needed + 10)
    dispatcher = make_dispatcher(bot, lease_s=120)

    run(dispatcher.run_once())

    first, second = (row(sessions, i) for i in ids)
    assert len(bot.sent) == 1 and first.sent_at is not None
    assert second.sent_at is None and second.attempts == 0
    assert second.next_attempt_at is not None and second.next_attempt_at <= clock.now

    run(dispatcher.run_once())
    assert len(bot.sent) == 2 and row(sessions, ids[1]).sent_at is not None


def test_a_send_with_exactly_the_needed_lease_left_goes_ahead(sessions, make_dispatcher, clock):
    needed = REQUEST_TIMEOUT_S + LEASE_MARGIN_S
    ids = add_trophies(sessions, 2)
    bot = slow_bot(clock, 120 - needed)
    run(make_dispatcher(bot, lease_s=120).run_once())
    assert len(bot.sent) == 2 and all(row(sessions, i).sent_at for i in ids)


def stale_and_owner(sessions, make_dispatcher, fake_bot, clock):
    """Worker A claims a row and stalls; B claims it after the lease ran out and now owns it."""
    outbox_id = add_outbox(sessions, "achievement_unlocked", {"user_id": 0, "code": "first"})
    worker_a, worker_b = make_dispatcher(fake_bot), make_dispatcher(fake_bot)
    [stale] = worker_a._claim()
    clock.advance(130)
    [owner] = worker_b._claim()
    assert (stale.attempts, owner.attempts) == (1, 2)
    return outbox_id, worker_a, worker_b, stale, owner


def test_a_stale_worker_cannot_mark_a_row_it_no_longer_owns_as_sent(
    sessions, make_dispatcher, fake_bot, clock, loud_logs
):
    outbox_id, worker_a, worker_b, stale, owner = stale_and_owner(
        sessions, make_dispatcher, fake_bot, clock
    )
    before = row(sessions, outbox_id)

    worker_a._mark_sent(stale, Wait(), None)

    after = row(sessions, outbox_id)
    assert after.sent_at is None and after.next_attempt_at == before.next_attempt_at
    assert f"outbox id={outbox_id} kind=achievement_unlocked" in loud_logs.text
    worker_b._mark_sent(owner, Wait(), None)
    assert row(sessions, outbox_id).sent_at is not None


def test_a_stale_worker_cannot_fail_or_release_a_row_it_no_longer_owns(
    sessions, make_dispatcher, fake_bot, clock
):
    outbox_id, worker_a, _, stale, _ = stale_and_owner(sessions, make_dispatcher, fake_bot, clock)
    before = row(sessions, outbox_id)

    worker_a._fail(stale)
    worker_a._release([stale], 500)

    after = row(sessions, outbox_id)
    assert (after.attempts, after.next_attempt_at, after.failed_at) == (
        before.attempts,
        before.next_attempt_at,
        None,
    )


def test_a_stale_worker_at_the_attempt_limit_cannot_park_a_row_another_worker_owns(
    sessions, make_dispatcher, fake_bot, clock
):
    outbox_id = add_outbox(sessions, "achievement_unlocked", {"user_id": 0, "code": "first"})
    worker_a = make_dispatcher(fake_bot, max_attempts=1)
    [stale] = worker_a._claim()
    clock.advance(130)
    make_dispatcher(fake_bot, max_attempts=5)._claim()

    worker_a._fail(stale)

    state = row(sessions, outbox_id)
    assert state.failed_at is None and state.attempts == 2


def flaky_mark_sent(dispatcher: OutboxDispatcher, failures: int) -> list[int]:
    calls: list[int] = []
    original = dispatcher._mark_sent

    def flaky(*args):
        calls.append(1)
        if len(calls) <= failures:
            raise OperationalError("UPDATE outbox", {}, Exception("connection lost"))
        return original(*args)

    dispatcher._mark_sent = flaky
    return calls


def test_a_db_blip_after_a_successful_send_does_not_cause_a_resend(
    sessions, fake_bot, make_dispatcher, clock
):
    outbox_id = add_outbox(sessions, "achievement_unlocked", {"user_id": 0, "code": "first"})
    dispatcher = make_dispatcher(fake_bot, mark_sent_backoff_s=0)
    calls = flaky_mark_sent(dispatcher, failures=2)

    run(dispatcher.run_once())

    assert len(calls) == 3 and fake_bot.calls == 1
    final = row(sessions, outbox_id)
    assert final.sent_at is not None and final.attempts == 1
    clock.advance(10_000)
    assert run(dispatcher.run_once()) == 0 and fake_bot.calls == 1


def test_when_the_db_stays_down_the_row_falls_back_to_a_retry(
    sessions, fake_bot, make_dispatcher, clock, loud_logs
):
    outbox_id = add_outbox(sessions, "achievement_unlocked", {"user_id": 0, "code": "first"})
    dispatcher = make_dispatcher(fake_bot, mark_sent_backoff_s=0)
    calls = flaky_mark_sent(dispatcher, failures=3)

    run(dispatcher.run_once())

    assert len(calls) == 3 and fake_bot.calls == 1
    state = row(sessions, outbox_id)
    assert state.sent_at is None and state.next_attempt_at == clock.now + dt.timedelta(seconds=10)
    assert "connection lost" not in loud_logs.text


def test_the_mark_sent_retries_wait_a_growing_delay(
    sessions, fake_bot, make_dispatcher, monkeypatch
):
    add_outbox(sessions, "achievement_unlocked", {"user_id": 0, "code": "first"})
    dispatcher = make_dispatcher(fake_bot, mark_sent_backoff_s=0.5)
    flaky_mark_sent(dispatcher, failures=2)
    pauses: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        pauses.append(seconds)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    run(dispatcher.run_once())
    assert pauses == [0.5, 1.0]


def test_claiming_skips_rows_another_worker_is_locking(sessions, make_dispatcher, fake_bot):
    ids = [add_outbox(sessions, "mystery", {"n": i}) for i in range(6)]
    dispatcher = make_dispatcher(fake_bot, batch_size=10)

    with sessions() as other:
        other.execute(select(Outbox).where(Outbox.id.in_(ids[:3])).with_for_update())
        claimed = [c.id for c in dispatcher._claim()]
        other.rollback()

    assert claimed == ids[3:]
    assert [c.id for c in dispatcher._claim()] == ids[:3]
    assert dispatcher._claim() == []


def test_two_workers_in_parallel_deliver_every_row_exactly_once(sessions, make_dispatcher, clock):
    count = 40
    user_id = add_user(sessions)
    for i in range(count):
        add_outbox(
            sessions,
            "achievement_unlocked",
            {
                "user_id": user_id,
                "season_year": 2027,
                "code": "first",
                "title": f"T{i}",
                "emoji": "x",
            },
        )

    class SlowBot(FakeBot):
        async def send_message(self, chat_id, text, **kwargs):
            await asyncio.sleep(0.005)
            return await super().send_message(chat_id, text, **kwargs)

    bots = [SlowBot(), SlowBot()]
    workers = [make_dispatcher(bot, batch_size=5) for bot in bots]

    async def drain(worker: OutboxDispatcher) -> None:
        while await worker.run_once():
            pass

    async def both() -> None:
        await asyncio.gather(*(drain(w) for w in workers))

    run(both())

    delivered = [m.text for bot in bots for m in bot.sent]
    assert len(delivered) == count == len(set(delivered))
    assert all(bot.sent for bot in bots)
    with sessions() as session:
        assert session.scalar(select(func.count()).where(Outbox.sent_at.is_(None))) == 0


def test_run_forever_polls_until_stopped(sessions, make_dispatcher, fake_bot):
    add_outbox(sessions, "mystery", {})

    async def go() -> None:
        stop = asyncio.Event()
        task = asyncio.create_task(
            make_dispatcher(fake_bot, poll_interval_s=0.01).run_forever(stop)
        )
        await asyncio.sleep(0.2)
        stop.set()
        await asyncio.wait_for(task, 2)

    run(go())
    assert row(sessions, outbox_ids(sessions, "mystery")[0]).sent_at is not None


def test_config_backoff_is_exponential_and_capped():
    cfg = DispatcherConfig(chat_id=1, backoff_base_s=10, backoff_max_s=100)
    assert [cfg.backoff_s(n) for n in (1, 2, 3, 4, 5, 9)] == [10, 20, 40, 80, 100, 100]
