import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import ConfigError, create_app
from app.settings import ApiSettings
from tests.auth.helpers import FAKE_TOKEN, GROUP_ID, ORIGIN

COMPLETE = {
    "TELEGRAM_BOT_TOKEN": FAKE_TOKEN,
    "TELEGRAM_GROUP_CHAT_ID": GROUP_ID,
    "WEBAPP_ORIGIN": ORIGIN,
}


@pytest.fixture
def no_env(monkeypatch):
    monkeypatch.delenv("ENV", raising=False)


def test_env_defaults_to_production(no_env):
    settings = ApiSettings(_env_file=None)
    assert settings.ENV == "production"
    assert settings.is_dev is False


def test_empty_env_var_is_still_production(monkeypatch):
    monkeypatch.setenv("ENV", "")
    assert ApiSettings(_env_file=None).is_dev is False


def test_dev_only_when_explicit(monkeypatch):
    monkeypatch.setenv("ENV", "dev")
    assert ApiSettings(_env_file=None).is_dev is True


def test_unset_env_applies_production_validation(no_env):
    with pytest.raises(ConfigError, match="missing required settings"):
        create_app(ApiSettings(_env_file=None))


def test_unset_env_refuses_dev_bypass_and_insecure_cookies(no_env):
    with pytest.raises(ConfigError, match="DEV_AUTH_TELEGRAM_ID"):
        create_app(ApiSettings(_env_file=None, DEV_AUTH_TELEGRAM_ID=555, **COMPLETE))
    with pytest.raises(ConfigError, match="COOKIE_SECURE"):
        create_app(ApiSettings(_env_file=None, COOKIE_SECURE=False, **COMPLETE))


def test_unset_env_hides_docs_and_sends_hsts(no_env):
    client = TestClient(create_app(ApiSettings(_env_file=None, **COMPLETE)))
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404
    assert "strict-transport-security" in client.get("/health").headers


def test_explicit_dev_keeps_docs(monkeypatch):
    monkeypatch.setenv("ENV", "dev")
    client = TestClient(create_app(ApiSettings(_env_file=None)))
    assert client.get("/openapi.json").status_code == 200


def test_widget_max_age_default_and_ceiling(no_env):
    assert ApiSettings(_env_file=None).WIDGET_MAX_AGE_S == 600
    assert ApiSettings(_env_file=None, WIDGET_MAX_AGE_S=900).WIDGET_MAX_AGE_S == 900
    for bad in (901, 0, -1):
        with pytest.raises(ValidationError):
            ApiSettings(_env_file=None, WIDGET_MAX_AGE_S=bad)


def test_map_proxy_defaults_and_public_prefix_shape():
    settings = ApiSettings(_env_file=None)
    assert (settings.MAP_CACHE_DIR, settings.MAP_PUBLIC_PREFIX) == ("var/map-cache", "/api")
    assert ApiSettings(_env_file=None, MAP_PUBLIC_PREFIX="/").MAP_PUBLIC_PREFIX == "/"
    for bad in ("api", "/api/", "/a b", "//x", "/api?x=1", "https://evil.example/api"):
        with pytest.raises(ValidationError):
            ApiSettings(_env_file=None, MAP_PUBLIC_PREFIX=bad)


@pytest.mark.parametrize(
    ("raw", "ids"),
    [
        (None, frozenset()),
        ("", frozenset()),
        ("  ", frozenset()),
        ("42", frozenset({42})),
        ("42, 7,42,", frozenset({42, 7})),
        (" 1 ,2 ,3", frozenset({1, 2, 3})),
    ],
)
def test_admin_telegram_ids_are_comma_separated_ints(monkeypatch, raw, ids):
    monkeypatch.delenv("ADMIN_TELEGRAM_IDS", raising=False)
    if raw is not None:
        monkeypatch.setenv("ADMIN_TELEGRAM_IDS", raw)
    assert ApiSettings(_env_file=None).ADMIN_TELEGRAM_IDS == ids


@pytest.mark.parametrize("raw", ["abc", "1;2", "1,x", "-5", "[1,2]", "1 2"])
def test_admin_telegram_ids_reject_anything_else_without_echoing_it(monkeypatch, raw):
    monkeypatch.setenv("ADMIN_TELEGRAM_IDS", raw)
    with pytest.raises(ValidationError) as exc:
        ApiSettings(_env_file=None)
    assert raw not in str(exc.value)
