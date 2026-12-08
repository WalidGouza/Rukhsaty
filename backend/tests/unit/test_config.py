import pytest

from app.core.config import ConfigError, load_settings

BASE = {
    "APP_ENV": "dev",
    "DATABASE_URL": "postgresql+psycopg://user:pass@localhost:5432/db",
    "AUTH_URL": "http://localhost:9999",
    "AUTH_JWT_SECRET": "a-test-secret-that-is-long-enough-123",
}


@pytest.mark.parametrize("raw", ["dev", "test", "prod"])
def test_accepts_each_valid_app_env(raw):
    assert load_settings({**BASE, "APP_ENV": raw}).app_env == raw


def test_app_env_ignores_case_and_whitespace():
    assert load_settings({**BASE, "APP_ENV": "  PrOd \n"}).app_env == "prod"


@pytest.mark.parametrize("app_env", [None, "", "staging"])
def test_rejects_missing_or_unknown_app_env(app_env):
    environ = {k: v for k, v in BASE.items() if k != "APP_ENV"}
    if app_env is not None:
        environ["APP_ENV"] = app_env
    with pytest.raises(ConfigError, match="APP_ENV must be one of dev, test, prod"):
        load_settings(environ)


@pytest.mark.parametrize("name", ["DATABASE_URL", "AUTH_URL", "AUTH_JWT_SECRET"])
def test_requires_each_variable(name):
    with pytest.raises(ConfigError, match=name):
        load_settings({k: v for k, v in BASE.items() if k != name})


def test_rejects_short_jwt_secret():
    with pytest.raises(ConfigError, match="at least 32"):
        load_settings({**BASE, "AUTH_JWT_SECRET": "too-short"})


def test_prod_rejects_the_dev_only_jwt_secret():
    dev_secret = "dev-only-insecure-jwt-secret-change-me"
    assert load_settings({**BASE, "AUTH_JWT_SECRET": dev_secret}).auth_jwt_secret == dev_secret
    with pytest.raises(ConfigError, match="dev-only"):
        load_settings({**BASE, "APP_ENV": "prod", "AUTH_JWT_SECRET": dev_secret})


@pytest.mark.parametrize(("app_env", "enabled"), [("dev", True), ("test", True), ("prod", False)])
def test_docs_enabled_outside_prod(app_env, enabled):
    assert load_settings({**BASE, "APP_ENV": app_env}).docs_enabled is enabled
