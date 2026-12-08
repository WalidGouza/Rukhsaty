from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.auth.models import User
from app.modules.employees.models import Department, Employee, RoleAssignment
from app.modules.organizations.models import Organization


@pytest.fixture
def org(db_session):
    organization = Organization(name="Atlas Demo")
    db_session.add(organization)
    db_session.flush()
    return organization


def _user(org, email="salma@atlas-demo.example", status="active"):
    return User(organization_id=org.id, email=email, status=status)


def _employee(org, user=None, first_name="Salma"):
    return Employee(
        organization_id=org.id,
        user_id=user.id if user else None,
        first_name=first_name,
        last_name="Bennani",
        hire_date=date(2024, 1, 15),
        status="active",
    )


def test_organization_defaults_to_casablanca_and_mad(db_session, org):
    db_session.refresh(org)
    assert org.timezone == "Africa/Casablanca"
    assert org.default_currency == "MAD"


def test_employee_can_exist_without_user(db_session, org):
    db_session.add(_employee(org))
    db_session.flush()


def test_user_can_be_linked_to_at_most_one_employee(db_session, org):
    user = _user(org)
    db_session.add(user)
    db_session.flush()
    db_session.add(_employee(org, user))
    db_session.flush()

    db_session.add(_employee(org, user, first_name="Other"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_user_email_is_unique_ignoring_case(db_session, org):
    db_session.add(_user(org, "salma@atlas-demo.example"))
    db_session.flush()
    db_session.add(_user(org, "Salma@Atlas-Demo.example"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_department_name_unique_within_organization(db_session, org):
    db_session.add(Department(organization_id=org.id, name="Finance"))
    db_session.flush()
    db_session.add(Department(organization_id=org.id, name="Finance"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_role_assignment_rejects_unknown_role_and_duplicates(db_session, org):
    user = _user(org)
    db_session.add(user)
    db_session.flush()
    db_session.add(RoleAssignment(organization_id=org.id, user_id=user.id, role="manager"))
    db_session.flush()

    with db_session.begin_nested(), pytest.raises(IntegrityError):
        db_session.add(RoleAssignment(organization_id=org.id, user_id=user.id, role="manager"))
        db_session.flush()
    with db_session.begin_nested(), pytest.raises(IntegrityError):
        db_session.add(RoleAssignment(organization_id=org.id, user_id=user.id, role="superuser"))
        db_session.flush()


def test_br_gen_05_users_and_employees_can_be_deactivated(db_session, org):
    user = _user(org, status="deactivated")
    db_session.add(user)
    db_session.flush()
    employee = _employee(org, user)
    employee.status = "deactivated"
    db_session.add(employee)
    db_session.flush()


@pytest.mark.parametrize("model", ["user", "employee"])
def test_br_gen_05_unknown_status_is_rejected(db_session, org, model):
    db_session.add(
        _user(org, status="deleted") if model == "user" else _employee_with(org, "deleted")
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_br_gen_05_user_with_history_cannot_be_hard_deleted(db_session, org):
    user = _user(org)
    db_session.add(user)
    db_session.flush()
    db_session.add(_employee(org, user))
    db_session.flush()

    db_session.delete(user)
    with pytest.raises(IntegrityError):
        db_session.flush()


def _employee_with(org, status):
    employee = _employee(org)
    employee.status = status
    return employee
