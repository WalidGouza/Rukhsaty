import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from app.core.config import Settings

BACKEND_DIR = Path(__file__).resolve().parents[1]

# Local default: the compose PostgreSQL on host port 5433. CI sets TEST_DATABASE_URL.
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://rukhsaty:rukhsaty@localhost:5433/rukhsaty_test"
)

TEST_JWT_SECRET = "test-only-jwt-secret-with-at-least-32-chars"

# Set before app.main is imported anywhere, since it builds the app at import time.
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", TEST_DATABASE_URL)
os.environ.setdefault("AUTH_URL", "http://auth.invalid")
os.environ.setdefault("AUTH_JWT_SECRET", TEST_JWT_SECRET)


def make_settings(**overrides) -> Settings:
    values = {
        "app_env": "test",
        "database_url": TEST_DATABASE_URL,
        "auth_url": "http://auth.invalid",
        "auth_jwt_secret": TEST_JWT_SECRET,
    }
    return Settings(**{**values, **overrides})


@pytest.fixture(scope="session")
def test_database_url() -> str:
    """URL of a dedicated test database, created on first use."""
    url = make_url(TEST_DATABASE_URL)
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()
    return TEST_DATABASE_URL


def run_alembic(database_url: str, action: str, revision: str) -> None:
    config = Config(BACKEND_DIR / "alembic.ini")
    config.attributes["database_url"] = database_url
    getattr(command, action)(config, revision)


@pytest.fixture(scope="session")
def migrated_engine(test_database_url):
    run_alembic(test_database_url, "upgrade", "head")
    engine = create_engine(test_database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(migrated_engine):
    """Session inside a transaction that is rolled back after the test."""
    with migrated_engine.connect() as conn:
        outer = conn.begin()
        session = Session(bind=conn, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            outer.rollback()
