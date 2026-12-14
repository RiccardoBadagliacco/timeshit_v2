import hashlib
import hmac
import json
import re
import time
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import parse_qsl

MAX_INIT_DATA_LEN = 8192
MAX_FUTURE_SKEW_S = 60
_HASH_RE = re.compile(r"[0-9a-f]{64}")


class InitDataErrorReason(StrEnum):
    MALFORMED = "malformed"
    BAD_SIGNATURE = "bad_signature"
    EXPIRED = "expired"
    FROM_FUTURE = "from_future"
    NO_USER = "no_user"


class InitDataError(Exception):
    def __init__(self, reason: InitDataErrorReason) -> None:
        super().__init__(f"invalid init data: {reason.value}")
        self.reason = reason


@dataclass(frozen=True)
class TelegramUser:
    id: int
    username: str | None
    first_name: str | None
    photo_url: str | None


@dataclass(frozen=True)
class InitData:
    user: TelegramUser
    auth_date: int


def _secret_key(bot_token: str) -> bytes:
    return hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()


def sign_data_check_string(pairs: dict[str, str], bot_token: str) -> str:
    data_check_string = "\n".join(f"{k}={pairs[k]}" for k in sorted(pairs))
    return hmac.new(_secret_key(bot_token), data_check_string.encode(), hashlib.sha256).hexdigest()


def _opt_str(value: object, max_len: int = 256) -> str | None:
    if isinstance(value, str) and 0 < len(value) <= max_len:
        return value
    return None


def _parse_user(raw: str) -> TelegramUser:
    try:
        data = json.loads(raw)
    except ValueError:
        raise InitDataError(InitDataErrorReason.MALFORMED) from None
    if not isinstance(data, dict):
        raise InitDataError(InitDataErrorReason.NO_USER)
    user_id = data.get("id")
    if type(user_id) is not int or user_id <= 0:
        raise InitDataError(InitDataErrorReason.NO_USER)
    photo_url = _opt_str(data.get("photo_url"), 2048)
    # The URL is rendered by the frontend: only accept https to rule out javascript:/data: payloads.
    if photo_url is not None and not photo_url.startswith("https://"):
        photo_url = None
    return TelegramUser(
        id=user_id,
        username=_opt_str(data.get("username")),
        first_name=_opt_str(data.get("first_name")),
        photo_url=photo_url,
    )


def validate_init_data(
    init_data: str, bot_token: str, *, max_age_s: int, now: float | None = None
) -> InitData:
    """Telegram Mini Apps initData check (bot-token HMAC).

    Per spec the data-check-string covers every received field except `hash`; `signature`
    (Ed25519, for third-party validation) is a received field and therefore included.
    """
    if not init_data or len(init_data) > MAX_INIT_DATA_LEN:
        raise InitDataError(InitDataErrorReason.MALFORMED)
    try:
        items = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        raise InitDataError(InitDataErrorReason.MALFORMED) from None

    pairs: dict[str, str] = {}
    for key, value in items:
        if key in pairs:
            raise InitDataError(InitDataErrorReason.MALFORMED)
        pairs[key] = value

    received_hash = pairs.pop("hash", "")
    if not _HASH_RE.fullmatch(received_hash):
        raise InitDataError(InitDataErrorReason.MALFORMED)
    expected = sign_data_check_string(pairs, bot_token)
    if not hmac.compare_digest(expected.encode(), received_hash.encode()):
        raise InitDataError(InitDataErrorReason.BAD_SIGNATURE)

    try:
        auth_date = int(pairs.get("auth_date", ""))
    except ValueError:
        raise InitDataError(InitDataErrorReason.MALFORMED) from None
    current = time.time() if now is None else now
    if auth_date - current > MAX_FUTURE_SKEW_S:
        raise InitDataError(InitDataErrorReason.FROM_FUTURE)
    if current - auth_date > max_age_s:
        raise InitDataError(InitDataErrorReason.EXPIRED)

    raw_user = pairs.get("user")
    if raw_user is None:
        raise InitDataError(InitDataErrorReason.NO_USER)
    return InitData(user=_parse_user(raw_user), auth_date=auth_date)


WIDGET_FIELDS = frozenset(
    {"id", "first_name", "last_name", "username", "photo_url", "auth_date", "hash"}
)
_WIDGET_MAX_FIELD_LEN = 2048
_DIGITS_RE = re.compile(r"[0-9]{1,20}")


def _widget_secret_key(bot_token: str) -> bytes:
    # Login Widget spec: plain SHA-256 of the token, unlike the Mini App "WebAppData" HMAC key.
    return hashlib.sha256(bot_token.encode()).digest()


def sign_widget_data(pairs: Mapping[str, str], bot_token: str) -> str:
    data_check_string = "\n".join(f"{k}={pairs[k]}" for k in sorted(pairs))
    return hmac.new(
        _widget_secret_key(bot_token), data_check_string.encode(), hashlib.sha256
    ).hexdigest()


def _widget_value(value: object) -> str:
    if isinstance(value, bool) or not isinstance(value, int | str):
        raise InitDataError(InitDataErrorReason.MALFORMED)
    text = str(value)
    if len(text) > _WIDGET_MAX_FIELD_LEN:
        raise InitDataError(InitDataErrorReason.MALFORMED)
    return text


def validate_widget_data(
    fields: Mapping[str, object], bot_token: str, *, max_age_s: int, now: float | None = None
) -> TelegramUser:
    """Telegram Login Widget check: every received field except `hash`, keyed by SHA256(token)."""
    if not fields or not set(fields) <= WIDGET_FIELDS:
        raise InitDataError(InitDataErrorReason.MALFORMED)
    pairs = {key: _widget_value(value) for key, value in fields.items()}

    received_hash = pairs.pop("hash", "")
    if not _HASH_RE.fullmatch(received_hash):
        raise InitDataError(InitDataErrorReason.MALFORMED)
    expected = sign_widget_data(pairs, bot_token)
    if not hmac.compare_digest(expected.encode(), received_hash.encode()):
        raise InitDataError(InitDataErrorReason.BAD_SIGNATURE)

    raw_date = pairs.get("auth_date", "")
    if not _DIGITS_RE.fullmatch(raw_date):
        raise InitDataError(InitDataErrorReason.MALFORMED)
    auth_date = int(raw_date)
    current = time.time() if now is None else now
    if auth_date - current > MAX_FUTURE_SKEW_S:
        raise InitDataError(InitDataErrorReason.FROM_FUTURE)
    if current - auth_date > max_age_s:
        raise InitDataError(InitDataErrorReason.EXPIRED)

    raw_id = pairs.get("id", "")
    if not _DIGITS_RE.fullmatch(raw_id) or int(raw_id) <= 0:
        raise InitDataError(InitDataErrorReason.NO_USER)
    photo_url = _opt_str(pairs.get("photo_url"), _WIDGET_MAX_FIELD_LEN)
    if photo_url is not None and not photo_url.startswith("https://"):
        photo_url = None
    return TelegramUser(
        id=int(raw_id),
        username=_opt_str(pairs.get("username")),
        first_name=_opt_str(pairs.get("first_name")),
        photo_url=photo_url,
    )
