"""Publishes outbox rows to the group.

A row is claimed with FOR UPDATE SKIP LOCKED and leased by pushing next_attempt_at forward, so no
database lock is held while Telegram is called and a worker that dies mid-send only delays the row
by the lease. sent_at is written once Telegram accepted the message. A crash between the two
repeats the announcement, never loses it. attempts counts tries started (the claim bumps it), so a
row that kills its worker every time is parked as failed too. Every write after the claim matches
the attempts number it claimed, so a worker whose lease ran out cannot touch a row that another
worker has claimed since.

Reminders are DMs: the payload names the internal user, the Telegram id is read when the message
goes out, and the conditions that justified it are checked again then. A row more than an hour past
its time is dropped, and a Telegram refusal marks the user as unreachable instead of retrying.
"""

import asyncio
import contextlib
import datetime as dt
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import InlineKeyboardMarkup
from sqlalchemy import delete, exists, or_, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.bot import formatting, texts
from app.gamification import SeasonConfig, load_season_config
from app.gamification.config import SeasonConfigNotFound
from app.models import AppUser, BotMessage, Outbox, PoopEntry, ReminderPref
from app.models.reminder import REMINDER_KINDS
from app.services import reminder_rules as rules

logger = logging.getLogger(__name__)

ENTRY_CREATED = "entry_created"
ENTRY_DELETED = "entry_deleted"
ACHIEVEMENT_UNLOCKED = "achievement_unlocked"
CHALLENGE_STARTED = "challenge_started"
CHALLENGE_CLOSED = "challenge_closed"

MAX_RETRY_AFTER_S = 3600.0
# Every Telegram call is cut off after this long; the bot's HTTP session uses the same value.
REQUEST_TIMEOUT_S = 20
# Lease that must remain, on top of a request, for a send to start: clock slack and a slow commit.
LEASE_MARGIN_S = 10.0
# The retraction of an announcement that is already gone is a success, not something to retry.
_GONE_MARKERS = ("message to delete not found", "message can't be deleted")
# A DM to somebody who never started the bot fails like this (a block is a TelegramForbiddenError).
_UNREACHABLE_MARKERS = ("chat not found",)


@dataclass(frozen=True)
class DispatcherConfig:
    chat_id: int
    batch_size: int = 10
    max_attempts: int = 8
    poll_interval_s: float = 2.0
    lease_s: float = 120.0
    backoff_base_s: float = 10.0
    backoff_max_s: float = 900.0
    defer_s: float = 5.0
    mark_sent_attempts: int = 3
    mark_sent_backoff_s: float = 0.2
    # Where the Mini App lives; the golden hour DM carries a button to it when this is set.
    origin: str | None = None

    def backoff_s(self, attempts: int) -> float:
        return min(self.backoff_max_s, self.backoff_base_s * 2 ** max(0, attempts - 1))


@dataclass(frozen=True, slots=True)
class Claimed:
    id: int
    kind: str
    payload: Mapping[str, Any]
    attempts: int
    lease_until: datetime | None = None


@dataclass(frozen=True, slots=True)
class Send:
    """`chat_id` None is the group. `user_id` marks a DM: a refusal then blocks that user."""

    text: str
    entry_id: int | None = None
    chat_id: int | None = None
    user_id: int | None = None
    markup: InlineKeyboardMarkup | None = None


@dataclass(frozen=True, slots=True)
class Retract:
    entry_id: int
    chat_id: int
    message_id: int


@dataclass(frozen=True, slots=True)
class Nothing:
    pass


@dataclass(frozen=True, slots=True)
class Wait:
    pass


Plan = Send | Retract | Nothing | Wait


def _int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _instant(value: object) -> dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = dt.datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def _refused(exc: TelegramForbiddenError | TelegramBadRequest) -> bool:
    if isinstance(exc, TelegramForbiddenError):
        return True
    return any(marker in exc.message.lower() for marker in _UNREACHABLE_MARKERS)


def _season_config(year: object) -> SeasonConfig | None:
    season_year = _int(year)
    if season_year is None:
        return None
    try:
        return load_season_config(season_year)
    except (SeasonConfigNotFound, ValueError):
        return None


class OutboxDispatcher:
    def __init__(
        self,
        bot: Bot,
        sessions: Callable[[], Session],
        config: DispatcherConfig,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._bot = bot
        self._sessions = sessions
        self._cfg = config
        self._clock = clock

    async def run_forever(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                handled = await self.run_once()
            except Exception as exc:
                logger.error("outbox cycle failed: %s", type(exc).__name__)
                handled = 0
            if handled >= self._cfg.batch_size:
                continue
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), self._cfg.poll_interval_s)

    async def run_once(self) -> int:
        batch = await asyncio.to_thread(self._claim)
        needed = timedelta(seconds=REQUEST_TIMEOUT_S + LEASE_MARGIN_S)
        for position, row in enumerate(batch):
            if row.lease_until is not None and row.lease_until - self._clock() < needed:
                # Slow sends ahead of it ate the lease: the send could outlive it and another
                # worker may claim the row meanwhile. The batch shares a lease, so the rest go back.
                await asyncio.to_thread(self._release, batch[position:], 0.0)
                break
            try:
                await self._deliver(row)
            except TelegramRetryAfter as exc:
                delay = min(float(exc.retry_after), MAX_RETRY_AFTER_S)
                logger.warning("outbox id=%s kind=%s rate limited by telegram", row.id, row.kind)
                # Not a failure of the row, so the attempt does not count. Telegram's limit is per
                # chat, so the rest of the batch would only be refused too.
                await asyncio.to_thread(self._release, batch[position:], delay)
                break
            except Exception as exc:
                logger.warning(
                    "outbox id=%s kind=%s attempt=%s failed: %s",
                    row.id,
                    row.kind,
                    row.attempts,
                    type(exc).__name__,
                )
                await asyncio.to_thread(self._fail, row)
        return len(batch)

    async def _deliver(self, row: Claimed) -> None:
        plan = await asyncio.to_thread(self._prepare, row)
        if isinstance(plan, Wait):
            await asyncio.to_thread(self._release, [row], self._cfg.defer_s)
            return
        if isinstance(plan, Send):
            try:
                sent = await self._bot.send_message(
                    self._cfg.chat_id if plan.chat_id is None else plan.chat_id,
                    plan.text,
                    parse_mode=ParseMode.HTML,
                    **({"reply_markup": plan.markup} if plan.markup is not None else {}),
                )
            except TelegramRetryAfter as exc:
                if plan.chat_id is None:
                    raise
                # Telegram limits a DM per chat: only this recipient has to wait.
                logger.warning("outbox id=%s kind=%s dm rate limited by telegram", row.id, row.kind)
                delay = min(float(exc.retry_after), MAX_RETRY_AFTER_S)
                await asyncio.to_thread(self._release, [row], delay)
                return
            except (TelegramForbiddenError, TelegramBadRequest) as exc:
                if plan.user_id is None or not _refused(exc):
                    raise
                await asyncio.to_thread(self._block_dm, plan.user_id)
                logger.info(
                    "outbox id=%s kind=%s refused by telegram, dm blocked", row.id, row.kind
                )
                await self._record(row, Nothing(), None)
                return
            await self._record(row, plan, sent.message_id)
        elif isinstance(plan, Retract):
            try:
                await self._bot.delete_message(plan.chat_id, plan.message_id)
            except TelegramBadRequest as exc:
                if not any(marker in exc.message.lower() for marker in _GONE_MARKERS):
                    raise
            await self._record(row, plan, None)
        else:
            await self._record(row, plan, None)
        logger.info("outbox id=%s kind=%s done", row.id, row.kind)

    async def _record(self, row: Claimed, plan: Plan, message_id: int | None) -> None:
        """Retries a database blip: the message is out, and a failed write would send it again."""
        attempts = max(1, self._cfg.mark_sent_attempts)
        for attempt in range(1, attempts + 1):
            try:
                await asyncio.to_thread(self._mark_sent, row, plan, message_id)
                return
            except SQLAlchemyError as exc:
                if attempt == attempts:
                    logger.error(
                        "outbox id=%s kind=%s delivered but not recorded: %s",
                        row.id,
                        row.kind,
                        type(exc).__name__,
                    )
                    raise
                logger.warning(
                    "outbox id=%s kind=%s recording failed (%s), retrying",
                    row.id,
                    row.kind,
                    type(exc).__name__,
                )
                await asyncio.sleep(self._cfg.mark_sent_backoff_s * 2 ** (attempt - 1))

    def _claim(self) -> list[Claimed]:
        now = self._clock()
        claimed: list[Claimed] = []
        with self._sessions() as session:
            rows = session.scalars(
                select(Outbox)
                .where(
                    Outbox.sent_at.is_(None),
                    Outbox.failed_at.is_(None),
                    or_(Outbox.next_attempt_at.is_(None), Outbox.next_attempt_at <= now),
                )
                .order_by(Outbox.id)
                .limit(self._cfg.batch_size)
                .with_for_update(skip_locked=True)
            ).all()
            for row in rows:
                if row.attempts >= self._cfg.max_attempts:
                    row.failed_at = now
                    row.next_attempt_at = None
                    logger.error("outbox id=%s kind=%s given up", row.id, row.kind)
                    continue
                row.attempts += 1
                row.next_attempt_at = now + timedelta(seconds=self._cfg.lease_s)
                claimed.append(
                    Claimed(row.id, row.kind, dict(row.payload), row.attempts, row.next_attempt_at)
                )
            session.commit()
        return claimed

    def _mark_sent(self, row: Claimed, plan: Plan, message_id: int | None) -> None:
        with self._sessions() as session:
            owned = session.execute(
                update(Outbox)
                .where(
                    Outbox.id == row.id, Outbox.sent_at.is_(None), Outbox.attempts == row.attempts
                )
                .values(sent_at=self._clock(), next_attempt_at=None)
            ).rowcount
            if not owned:
                logger.warning(
                    "outbox id=%s kind=%s delivered by a worker that lost it", row.id, row.kind
                )
            if isinstance(plan, Send) and plan.entry_id is not None and message_id is not None:
                session.execute(
                    pg_insert(BotMessage)
                    .values(
                        outbox_kind=row.kind,
                        entry_id=plan.entry_id,
                        chat_id=self._cfg.chat_id,
                        message_id=message_id,
                    )
                    .on_conflict_do_nothing()
                )
            elif isinstance(plan, Retract):
                session.execute(
                    delete(BotMessage).where(
                        BotMessage.outbox_kind == ENTRY_CREATED,
                        BotMessage.entry_id == plan.entry_id,
                    )
                )
            session.commit()

    def _block_dm(self, user_id: int) -> None:
        blocked_at = self._clock()
        with self._sessions() as session:
            session.execute(
                pg_insert(ReminderPref)
                .values(user_id=user_id, dm_blocked_at=blocked_at)
                .on_conflict_do_update(
                    index_elements=[ReminderPref.user_id], set_={"dm_blocked_at": blocked_at}
                )
            )
            session.commit()

    def _fail(self, row: Claimed) -> None:
        now = self._clock()
        give_up = row.attempts >= self._cfg.max_attempts
        delay = self._cfg.backoff_s(row.attempts)
        with self._sessions() as session:
            owned = session.execute(
                update(Outbox)
                .where(
                    Outbox.id == row.id, Outbox.sent_at.is_(None), Outbox.attempts == row.attempts
                )
                .values(
                    failed_at=now if give_up else None,
                    next_attempt_at=None if give_up else now + timedelta(seconds=delay),
                )
            ).rowcount
            session.commit()
        if give_up and owned:
            logger.error(
                "outbox id=%s kind=%s given up after %s attempts", row.id, row.kind, row.attempts
            )

    def _release(self, rows: list[Claimed], delay_s: float) -> None:
        """Hand rows back without having tried them, so the attempt the claim counted is undone."""
        if not rows:
            return
        retry_at = self._clock() + timedelta(seconds=delay_s)
        with self._sessions() as session:
            session.execute(
                update(Outbox)
                .where(
                    tuple_(Outbox.id, Outbox.attempts).in_([(r.id, r.attempts) for r in rows]),
                    Outbox.sent_at.is_(None),
                )
                .values(next_attempt_at=retry_at, attempts=Outbox.attempts - 1)
            )
            session.commit()

    def _prepare(self, row: Claimed) -> Plan:
        with self._sessions() as session:
            if row.kind == ENTRY_CREATED:
                return self._plan_entry_created(session, row)
            if row.kind == ENTRY_DELETED:
                return self._plan_entry_deleted(session, row)
            if row.kind == ACHIEVEMENT_UNLOCKED:
                return self._plan_achievement(session, row)
            if row.kind in REMINDER_KINDS:
                return self._plan_reminder(session, row)
            if row.kind in (CHALLENGE_STARTED, CHALLENGE_CLOSED):
                return self._plan_challenge(row)
        logger.info("outbox id=%s kind=%s skipped: unknown kind", row.id, row.kind)
        return Nothing()

    def _name(self, session: Session, payload: Mapping[str, Any], user_id: int | None) -> str:
        first_name, username = _str(payload.get("first_name")), _str(payload.get("username"))
        if not (first_name or username) and user_id is not None:
            found = session.execute(
                select(AppUser.first_name, AppUser.username).where(AppUser.id == user_id)
            ).one_or_none()
            if found is not None:
                first_name, username = found
        return formatting.display_name(first_name, username)

    def _plan_entry_created(self, session: Session, row: Claimed) -> Plan:
        payload = row.payload
        entry_id = _int(payload.get("entry_id"))
        user_id = _int(payload.get("user_id"))
        note = _str(payload.get("note"))
        if entry_id is not None:
            # Columns only: the coordinates of an entry are never loaded here.
            entry = session.execute(
                select(PoopEntry.user_id, PoopEntry.deleted_at, PoopEntry.note_private).where(
                    PoopEntry.id == entry_id
                )
            ).one_or_none()
            if entry is None or entry.deleted_at is not None:
                return Nothing()
            if session.get(BotMessage, (ENTRY_CREATED, entry_id)) is not None:
                return Nothing()
            user_id = user_id if user_id is not None else entry.user_id
            if entry.note_private:
                note = None
        text = formatting.entry_created_text(
            payload,
            name=self._name(session, payload, user_id),
            note=note,
            cfg=_season_config(payload.get("season_year")),
        )
        return Send(text, entry_id)

    def _plan_entry_deleted(self, session: Session, row: Claimed) -> Plan:
        entry_id = _int(row.payload.get("entry_id"))
        if entry_id is None:
            return Nothing()
        # Checked before the stored message: a worker that is sending the announcement right now
        # commits the message id together with sent_at, so "nothing pending" implies "id visible".
        announcing = session.scalar(
            select(
                exists().where(
                    Outbox.kind == ENTRY_CREATED,
                    Outbox.id < row.id,
                    Outbox.sent_at.is_(None),
                    Outbox.failed_at.is_(None),
                    Outbox.payload.contains({"entry_id": entry_id}),
                )
            )
        )
        if announcing:
            return Wait()
        stored = session.get(BotMessage, (ENTRY_CREATED, entry_id))
        if stored is None:
            return Nothing()
        return Retract(entry_id, stored.chat_id, stored.message_id)

    def _plan_achievement(self, session: Session, row: Claimed) -> Plan:
        payload = row.payload
        entry_id = _int(payload.get("entry_id"))
        if entry_id is not None:
            earned_by = session.execute(
                select(PoopEntry.deleted_at).where(PoopEntry.id == entry_id)
            ).one_or_none()
            if earned_by is None or earned_by.deleted_at is not None:
                return Nothing()
        cfg = _season_config(payload.get("season_year"))
        code = _str(payload.get("code"))
        secret = payload.get("hidden") is True
        if not secret:
            try:
                secret = cfg is None or code is None or cfg.achievement(code).hidden
            except KeyError:
                secret = True
        name = self._name(session, payload, _int(payload.get("user_id")))
        return Send(
            formatting.achievement_text(
                name=name, title=payload.get("title"), emoji=payload.get("emoji"), secret=secret
            )
        )

    def _plan_challenge(self, row: Claimed) -> Plan:
        payload = row.payload
        if row.kind == CHALLENGE_STARTED:
            return Send(
                formatting.challenge_started_text(
                    team_a=payload.get("team_a"), team_b=payload.get("team_b")
                )
            )
        closed = formatting.challenge_closed_text(
            winner=payload.get("winner"),
            team_a=payload.get("team_a"),
            team_b=payload.get("team_b"),
            score_a=payload.get("score_a"),
            score_b=payload.get("score_b"),
        )
        return Nothing() if closed is None else Send(closed)

    def _plan_reminder(self, session: Session, row: Claimed) -> Plan:
        payload = row.payload
        user_id = _int(payload.get("user_id"))
        slot = _str(payload.get("slot"))
        due = _instant(payload.get("due_at"))
        if user_id is None or slot is None or due is None:
            return self._skip(row, "malformed")
        if self._clock() - due > rules.STALE_AFTER:
            return self._skip(row, "stale")
        # The switches and the block are read again: they may have changed since it was queued.
        telegram_id = session.scalar(select(AppUser.telegram_id).where(AppUser.id == user_id))
        if telegram_id is None or not rules.may_receive(session, user_id, row.kind):
            return self._skip(row, "recipient no longer reachable")

        markup = None
        if row.kind == rules.GOLDEN_HOUR:
            day = _slot_day(slot)
            if day is None:
                return self._skip(row, "malformed")
            if session.scalar(
                select(
                    exists().where(
                        PoopEntry.user_id == user_id,
                        PoopEntry.local_date == day,
                        PoopEntry.deleted_at.is_(None),
                    )
                )
            ):
                return self._skip(row, "already logged")
            text = formatting.GOLDEN_HOUR_TEXT
            if self._cfg.origin:
                markup = texts.app_keyboard(self._cfg.origin)
        elif row.kind == rules.WATER:
            day, hour, goal = _slot_day(slot), _slot_hour(slot), _int(payload.get("goal_ml"))
            if day is None or hour is None or goal is None:
                return self._skip(row, "malformed")
            drunk = rules.drunk_on(session, [user_id], day).get(user_id, 0)
            if not rules.is_behind(drunk, goal, hour):
                return self._skip(row, "no longer behind")
            text = formatting.water_text(drunk_ml=drunk, goal_ml=goal)
        elif row.kind in (rules.OVERTAKE, rules.OVERTAKE_CLOSE):
            rank, gap = _int(payload.get("rank")), _int(payload.get("gap_g"))
            actor = _int(payload.get("actor_user_id"))
            if gap is None or actor is None:
                return self._skip(row, "malformed")
            caused_by = _int(payload.get("entry_id"))
            if caused_by is not None and not session.scalar(
                select(exists().where(PoopEntry.id == caused_by, PoopEntry.deleted_at.is_(None)))
            ):
                return self._skip(row, "entry deleted")
            name = self._name(session, {}, actor)
            if row.kind == rules.OVERTAKE_CLOSE:
                text = formatting.overtake_close_text(name=name, gap_g=gap)
            elif rank is None:
                return self._skip(row, "malformed")
            else:
                text = formatting.overtake_text(name=name, rank=rank, gap_g=gap)
        else:
            built = _bulletin_text(payload)
            if built is None:
                return self._skip(row, "malformed")
            text = built
        return Send(text, chat_id=telegram_id, user_id=user_id, markup=markup)

    def _skip(self, row: Claimed, why: str) -> Nothing:
        logger.info("outbox id=%s kind=%s skipped: %s", row.id, row.kind, why)
        return Nothing()


def _day(value: object) -> dt.date | None:
    try:
        return dt.date.fromisoformat(value[:10]) if isinstance(value, str) else None
    except ValueError:
        return None


def _slot_day(slot: str) -> dt.date | None:
    return _day(slot)


def _slot_hour(slot: str) -> int | None:
    """Water slots read YYYY-MM-DDTHH."""
    hour = slot[11:]
    return int(hour) if len(slot) == 13 and slot[10] == "T" and hour.isdigit() else None


def _bulletin_text(payload: Mapping[str, Any]) -> str | None:
    week_from, week_to = _day(payload.get("week_from")), _day(payload.get("week_to"))
    entries, active_days = _int(payload.get("entries")), _int(payload.get("active_days"))
    if week_from is None or week_to is None or entries is None or active_days is None:
        return None
    challenge = payload.get("challenge")
    return formatting.sunday_bulletin_text(
        week_from=week_from,
        week_to=week_to,
        entries=entries,
        active_days=active_days,
        score=_int(payload.get("score")),
        peak_hour=_int(payload.get("peak_hour")),
        challenge=challenge if isinstance(challenge, Mapping) else None,
    )
