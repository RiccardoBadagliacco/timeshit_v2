import json
import time
from urllib.parse import urlencode

from app.auth.telegram import sign_data_check_string, sign_widget_data
from app.settings import ApiSettings

FAKE_TOKEN = "123456:TEST-fake-token_DO-NOT-USE-abcdefghijk"
GROUP_ID = -1001234567890
ORIGIN = "https://pooplog.example"


class FakeChecker:
    def __init__(self, result: bool | None = True) -> None:
        self.result = result
        self.calls: list[int] = []

    def is_member(self, telegram_id: int) -> bool | None:
        self.calls.append(telegram_id)
        return self.result


def make_init_data(
    *,
    token: str = FAKE_TOKEN,
    user: dict | None = None,
    auth_date: int | None = None,
    extra: dict[str, str] | None = None,
) -> str:
    pairs = {
        "auth_date": str(int(time.time()) if auth_date is None else auth_date),
        "query_id": "AAH-test",
        "user": json.dumps(
            user or {"id": 4242, "first_name": "Mario", "username": "mario"},
            separators=(",", ":"),
        ),
        **(extra or {}),
    }
    pairs["hash"] = sign_data_check_string(pairs, token)
    return urlencode(pairs)


def tma(init_data: str) -> dict[str, str]:
    return {"Authorization": f"tma {init_data}"}


def make_settings(**overrides: object) -> ApiSettings:
    base: dict[str, object] = {
        "ENV": "production",
        "TELEGRAM_BOT_TOKEN": FAKE_TOKEN,
        "TELEGRAM_GROUP_CHAT_ID": GROUP_ID,
        "WEBAPP_ORIGIN": ORIGIN,
        "DEV_AUTH_TELEGRAM_ID": None,
    }
    base.update(overrides)
    return ApiSettings(_env_file=None, **base)


SESSION_COOKIE = "__Host-pl_session"
CSRF_COOKIE = "__Host-pl_csrf"


def make_widget_data(
    *,
    token: str = FAKE_TOKEN,
    user: dict | None = None,
    auth_date: int | None = None,
    webapp_key: bool = False,
) -> dict[str, object]:
    fields: dict[str, object] = {
        "id": 4242,
        "first_name": "Mario",
        "username": "mario",
        "photo_url": "https://t.me/i/userpic/320/mario.jpg",
        **(user or {}),
        "auth_date": int(time.time()) if auth_date is None else auth_date,
    }
    fields = {k: v for k, v in fields.items() if v is not None}
    pairs = {k: str(v) for k, v in fields.items()}
    if webapp_key:
        fields["hash"] = sign_data_check_string(pairs, token)
    else:
        fields["hash"] = sign_widget_data(pairs, token)
    return fields
