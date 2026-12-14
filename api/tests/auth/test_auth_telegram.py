import json
import time
from urllib.parse import parse_qsl, urlencode

import pytest

from app.auth.telegram import (
    InitDataError,
    InitDataErrorReason,
    sign_data_check_string,
    validate_init_data,
)
from tests.auth.helpers import FAKE_TOKEN, make_init_data

DAY = 86400


def _validate(init_data: str, token: str = FAKE_TOKEN, now: float | None = None):
    return validate_init_data(init_data, token, max_age_s=DAY, now=now)


def _reason(init_data: str, **kwargs) -> InitDataErrorReason:
    with pytest.raises(InitDataError) as exc:
        _validate(init_data, **kwargs)
    return exc.value.reason


def _tamper(init_data: str, key: str, value: str) -> str:
    pairs = dict(parse_qsl(init_data))
    pairs[key] = value
    return urlencode(pairs)


def test_valid_signature_extracts_user():
    data = _validate(
        make_init_data(
            user={
                "id": 777,
                "username": "luigi",
                "first_name": "Luigi",
                "photo_url": "https://t.me/i/userpic/320/x.svg",
            }
        )
    )
    assert data.user.id == 777
    assert data.user.username == "luigi"
    assert data.user.first_name == "Luigi"
    assert data.user.photo_url == "https://t.me/i/userpic/320/x.svg"


def test_signature_field_is_part_of_data_check_string():
    signed = make_init_data(extra={"signature": "ed25519-sig"})
    assert _validate(signed).user.id == 4242
    assert _reason(_tamper(signed, "signature", "other")) is InitDataErrorReason.BAD_SIGNATURE


def test_tampered_hash_rejected():
    signed = make_init_data()
    original = dict(parse_qsl(signed))["hash"]
    flipped = ("0" if original[0] != "0" else "1") + original[1:]
    assert _reason(_tamper(signed, "hash", flipped)) is InitDataErrorReason.BAD_SIGNATURE


def test_altered_user_field_rejected():
    signed = make_init_data()
    forged = json.dumps({"id": 1, "first_name": "Admin"})
    assert _reason(_tamper(signed, "user", forged)) is InitDataErrorReason.BAD_SIGNATURE


def test_added_field_rejected():
    signed = make_init_data()
    assert _reason(signed + "&chat_type=private") is InitDataErrorReason.BAD_SIGNATURE


def test_other_bot_token_rejected():
    signed = make_init_data(token="999999:another-bot-token")
    assert _reason(signed) is InitDataErrorReason.BAD_SIGNATURE


def test_expired_auth_date_rejected():
    now = time.time()
    assert _validate(make_init_data(auth_date=int(now - DAY + 30)), now=now)
    signed = make_init_data(auth_date=int(now - DAY - 1))
    assert _reason(signed, now=now) is InitDataErrorReason.EXPIRED


def test_future_auth_date_rejected():
    now = time.time()
    assert _validate(make_init_data(auth_date=int(now + 30)), now=now)
    signed = make_init_data(auth_date=int(now + 120))
    assert _reason(signed, now=now) is InitDataErrorReason.FROM_FUTURE


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "garbage",
        "auth_date=1&user=%7B%7D",
        "hash=nothex&auth_date=1",
        "hash=" + "a" * 64 + "&hash=" + "a" * 64,
        "x" * 9000,
    ],
)
def test_malformed_rejected(raw):
    assert _reason(raw) in (InitDataErrorReason.MALFORMED, InitDataErrorReason.BAD_SIGNATURE)


def _signed(pairs: dict[str, str]) -> str:
    return urlencode({**pairs, "hash": sign_data_check_string(pairs, FAKE_TOKEN)})


def test_missing_or_invalid_user_rejected():
    now = str(int(time.time()))
    assert _reason(_signed({"auth_date": now})) is InitDataErrorReason.NO_USER
    for user in ('{"id":"5"}', '{"id":true}', '{"id":-3}', "[1]"):
        assert _reason(_signed({"auth_date": now, "user": user})) is InitDataErrorReason.NO_USER


def test_missing_auth_date_rejected():
    assert _reason(_signed({"user": '{"id":5}'})) is InitDataErrorReason.MALFORMED


def test_non_https_photo_url_dropped():
    data = _validate(make_init_data(user={"id": 5, "photo_url": "javascript:alert(1)"}))
    assert data.user.photo_url is None


def test_error_message_has_no_input_or_token():
    signed = make_init_data(token="999999:another-bot-token")
    with pytest.raises(InitDataError) as exc:
        _validate(signed)
    text = str(exc.value) + repr(exc.value)
    assert FAKE_TOKEN not in text
    assert "another-bot-token" not in text
    assert "Mario" not in text
