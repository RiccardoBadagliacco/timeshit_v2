import logging
import re
import threading
import time
from collections.abc import Callable
from typing import Protocol

import httpx

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org"
_MEMBER_STATUSES = frozenset({"member", "administrator", "creator"})
_NON_MEMBER_STATUSES = frozenset({"left", "kicked"})
_TOKEN_RE = re.compile(r"bot\d+:[A-Za-z0-9_-]+")


class _RedactBotToken(logging.Filter):
    # httpx logs every request URL at INFO and the Bot API puts the token in the path.
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        if _TOKEN_RE.search(message):
            record.msg = _TOKEN_RE.sub("bot<redacted>", message)
            record.args = None
        return True


_redactor = _RedactBotToken()
for _name in ("httpx", "httpcore"):
    _target = logging.getLogger(_name)
    if _redactor not in _target.filters:
        _target.addFilter(_redactor)


class MembershipChecker(Protocol):
    def is_member(self, telegram_id: int) -> bool | None:
        """True/False when known, None when the source of truth is unreachable."""
        ...


class TelegramMembershipChecker:
    def __init__(
        self,
        bot_token: str,
        chat_id: int,
        *,
        client: httpx.Client | None = None,
        ttl_s: float = 600.0,
        negative_ttl_s: float = 60.0,
        timeout_s: float = 5.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._url = f"{TELEGRAM_API}/bot{bot_token}/getChatMember"
        self._chat_id = chat_id
        self._client = client or httpx.Client()
        self._owns_client = client is None
        self._ttl_s = ttl_s
        self._negative_ttl_s = negative_ttl_s
        self._timeout_s = timeout_s
        self._clock = clock
        self._cache: dict[int, tuple[bool, float]] = {}
        self._lock = threading.Lock()

    def __repr__(self) -> str:
        return f"TelegramMembershipChecker(chat_id={self._chat_id})"

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def is_member(self, telegram_id: int) -> bool | None:
        now = self._clock()
        with self._lock:
            cached = self._cache.get(telegram_id)
            if cached is not None and cached[1] > now:
                return cached[0]
        result = self._fetch(telegram_id)
        if result is not None:
            ttl = self._ttl_s if result else self._negative_ttl_s
            with self._lock:
                self._cache[telegram_id] = (result, now + ttl)
        return result

    def _fetch(self, telegram_id: int) -> bool | None:
        # Never log/raise the httpx exception itself: its str() and request carry the token URL.
        try:
            response = self._client.post(
                self._url,
                json={"chat_id": self._chat_id, "user_id": telegram_id},
                timeout=self._timeout_s,
            )
            status_code = response.status_code
            payload = response.json() if status_code in (200, 400) else None
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("telegram getChatMember unavailable: %s", type(exc).__name__)
            return None

        if status_code == 400:
            # Bot API answers 400 for users that never joined (e.g. PARTICIPANT_ID_INVALID).
            return False
        if status_code != 200 or not isinstance(payload, dict) or payload.get("ok") is not True:
            logger.warning("telegram getChatMember unexpected response: http %s", status_code)
            return None
        result = payload.get("result")
        status = result.get("status") if isinstance(result, dict) else None
        if status in _MEMBER_STATUSES:
            return True
        if status == "restricted":
            return result.get("is_member") is True
        if status in _NON_MEMBER_STATUSES:
            return False
        logger.warning("telegram getChatMember unknown status")
        return None
