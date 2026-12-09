import uuid
from datetime import UTC, date, datetime

import pytest
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.auth.service import CurrentUser
from app.modules.employees import service as employees_service
from app.modules.employees.models import Department, Employee, RoleAssignment
from app.modules.organizations.models import Organization
from tests.api.conftest import PASSWORD, login

EMAIL = "rachid@atlas-demo.example"


@pytest.fixture
def team(engine, provider):
    """An organization with a manager (no login) and Rachid, who has a login and two roles."""
    with Session(engine) as session, session.begin():
        org = Organization(name="Atlas Demo")
        session.add(org)
        session.flush()
        ops = Department(organization_id=org.id, name="Opérations")
        boss = Employee(
            organization_id=org.id,
            first_name="Youssef",
            last_name="Alaoui",
            hire_date=date(2015, 3, 2),
            status="active",
        )
        user = User(
            organization_id=org.id,
            email=EMAIL,
            status="active",
            auth_user_id=provider.add_user(EMAIL, PASSWORD),
        )
        session.add_all([ops, boss, user])
        session.flush()
        session.add_all(
            [
                Employee(
                    organization_id=org.id,
                    user_id=user.id,
                    first_name="Rachid",
                    last_name="Amrani",
                    department_id=ops.id,
                    manager_id=boss.id,
                    hire_date=date(2017, 7, 1),
                    status="active",
                ),
                RoleAssignment(organization_id=org.id, user_id=user.id, role="manager"),
                RoleAssignment(organization_id=org.id, user_id=user.id, role="employee"),
            ]
        )
        return {"organization_id": org.id, "user_id": user.id}


def test_my_profile_shows_name_email_department_manager_and_roles(client, team):
    login(client, email=EMAIL)
    response = client.get("/me")
    assert response.status_code == 200
    assert response.json() == {
        "first_name": "Rachid",
        "last_name": "Amrani",
        "job_title": None,
        "email": EMAIL,
        "department": "Opérations",
        "manager": "Youssef Alaoui",
        "roles": ["employee", "manager"],
    }


def test_profile_without_department_or_manager_returns_nulls(client, make_user):
    make_user()
    login(client)
    body = client.get("/me").json()
    assert body["department"] is None
    assert body["manager"] is None
    assert body["roles"] == []


def test_my_profile_requires_login(client):
    response = client.get("/me")
    assert response.status_code == 401
    assert response.json() == {"error": "not_authenticated"}


def test_br_gen_01_profile_lookup_is_scoped_to_the_callers_organization(engine, team):
    other_org = CurrentUser(
        user_id=team["user_id"],
        organization_id=uuid.uuid4(),
        session_id=uuid.uuid4(),
        session_expires_at=datetime.now(UTC),
    )
    with Session(engine) as session, pytest.raises(employees_service.ProfileNotFound):
        employees_service.get_my_profile(session, other_org)
