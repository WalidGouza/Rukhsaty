"""Fixtures for tests that go through the real app with a fake auth provider."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.main import create_app
from app.modules.auth.models import User
from app.modules.employees.models import Employee
from app.modules.organizations.models import Organization
from tests.conftest import TEST_JWT_SECRET, make_settings
from tests.fakes import FakeAuthProvider

EMAIL = "salma@atlas-demo.example"
PASSWORD = "correct-horse-battery"
COOKIE = "rukhsaty_session"


def _truncate(engine):
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE audit_log, leave_request, leave_balance_entry, leave_type, "
                'public_holiday, revoked_session, role_assignment, employee, department, "user", '
                "organization CASCADE"
            )
        )


@pytest.fixture
def engine(migrated_engine):
    """These tests go through the real app, which commits: start and end with empty tables."""
    _truncate(migrated_engine)
    yield migrated_engine
    _truncate(migrated_engine)


@pytest.fixture
def provider():
    return FakeAuthProvider(TEST_JWT_SECRET)


@pytest.fixture
def make_user(engine, provider):
    def _make(email=EMAIL, status="active"):
        auth_id = provider.add_user(email, PASSWORD)
        with Session(engine) as session, session.begin():
            org = Organization(name="Atlas Demo")
            session.add(org)
            session.flush()
            user = User(organization_id=org.id, email=email, status=status, auth_user_id=auth_id)
            session.add(user)
            session.flush()
            session.add(
                Employee(
                    organization_id=org.id,
                    user_id=user.id,
                    first_name="Salma",
                    last_name="Idrissi",
                    hire_date=date(2020, 1, 1),
                    status="active",
                )
            )
            return user.id

    return _make


@pytest.fixture
def client(engine, provider, test_database_url):
    app = create_app(make_settings(database_url=test_database_url))
    app.state.auth_provider = provider
    return TestClient(app)


def login(client, email=EMAIL, password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})
