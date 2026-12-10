"""Fixtures for tests that go through the real app with a fake auth provider."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.main import create_app
from app.modules.audit.models import AuditLog
from app.modules.auth.models import User
from app.modules.employees.models import Department, Employee, RoleAssignment
from app.modules.organizations.models import Organization
from tests.conftest import TEST_JWT_SECRET, make_settings
from tests.fakes import FakeAuthProvider, FakeMailer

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
def mailer():
    return FakeMailer()


@pytest.fixture
def client(engine, provider, mailer, test_database_url):
    app = create_app(make_settings(database_url=test_database_url))
    app.state.auth_provider = provider
    app.state.mailer = mailer
    return TestClient(app)


def login(client, email=EMAIL, password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


@pytest.fixture
def org(engine, provider):
    """Rachid manages Fatima, who manages Mehdi. Old is deactivated. Karim is HR, Nadia admin,
    Omar manager. Other Co. has its own HR user and an employee."""
    ids = {}
    with Session(engine) as s, s.begin():

        def person(o, first, *, login=None, roles=(), dept=None, manager=None, status="active"):
            user = None
            if login:
                email = f"{login}@atlas.example"
                user = User(
                    organization_id=o.id,
                    email=email,
                    status="active",
                    auth_user_id=provider.add_user(email, PASSWORD),
                )
                s.add(user)
                s.flush()
                s.add_all(
                    RoleAssignment(organization_id=o.id, user_id=user.id, role=r)
                    for r in ("employee", *roles)
                )
            emp = Employee(
                organization_id=o.id,
                user_id=user.id if user else None,
                first_name=first,
                last_name="Test",
                department_id=ids[dept] if dept else None,
                manager_id=ids[manager] if manager else None,
                hire_date=date(2020, 1, 1),
                status=status,
            )
            s.add(emp)
            s.flush()
            ids[first] = emp.id

        atlas, other = Organization(name="Atlas"), Organization(name="Other Co")
        s.add_all([atlas, other])
        s.flush()
        for o, name in ((atlas, "Opérations"), (atlas, "Vide"), (other, "Secret")):
            d = Department(organization_id=o.id, name=name)
            s.add(d)
            s.flush()
            ids[name] = d.id

        person(atlas, "Rachid", login="manager", roles=("manager",), dept="Opérations")
        person(atlas, "Fatima", login="employee", dept="Opérations", manager="Rachid")
        person(atlas, "Mehdi", dept="Opérations", manager="Fatima")
        person(atlas, "Old", dept="Vide", status="deactivated")
        person(atlas, "Karim", login="hr", roles=("hr",))
        person(atlas, "Nadia", login="admin", roles=("admin",))
        person(atlas, "Omar", login="finance", roles=("finance",))
        person(other, "Outsider", login="outsider", roles=("hr",), dept="Secret")
    return ids


def as_(client, who):
    assert login(client, email=f"{who}@atlas.example").status_code == 204
    return client


def audit_entries(engine, action):
    with Session(engine) as s:
        return list(s.scalars(select(AuditLog).where(AuditLog.action == action)))
