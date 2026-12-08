import pytest

from app.core.config import ConfigError, load_settings

DB_URL = "postgresql+psycopg://user:pass@localhost:5432/db"


@pytest.mark.parametrize("raw", ["dev", "test", "prod"])
def test_accepts_each_valid_app_env(raw):
    assert load_settings({"APP_ENV": raw, "DATABASE_URL": DB_URL}).app_env == raw


def test_app_env_ignores_case_and_whitespace():
    assert load_settings({"APP_ENV": "  PrOd \n", "DATABASE_URL": DB_URL}).app_env == "prod"


@pytest.mark.parametrize("environ", [{}, {"APP_ENV": ""}, {"APP_ENV": "staging"}])
def test_rejects_missing_or_unknown_app_env(environ):
    with pytest.raises(ConfigError, match="APP_ENV must be one of dev, test, prod"):
        load_settings({**environ, "DATABASE_URL": DB_URL})


def test_requires_database_url():
    with pytest.raises(ConfigError, match="DATABASE_URL"):
        load_settings({"APP_ENV": "dev"})


@pytest.mark.parametrize(("app_env", "enabled"), [("dev", True), ("test", True), ("prod", False)])
def test_docs_enabled_outside_prod(app_env, enabled):
    assert load_settings({"APP_ENV": app_env, "DATABASE_URL": DB_URL}).docs_enabled is enabled
