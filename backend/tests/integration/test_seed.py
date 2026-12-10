from datetime import date

from sqlalchemy import func, select

from app.modules.auth.models import User
from app.modules.employees.models import Department, Employee, RoleAssignment
from app.modules.leave.models import LeaveBalanceEntry, LeaveRequest, LeaveType
from app.modules.organizations.models import Organization, PublicHoliday
from scripts.seed import DEMO_ROLES, ensure_demo_logins, seed, seed_leave
from tests.conftest import TEST_JWT_SECRET
from tests.fakes import FakeAuthProvider


def _count(session, model):
    return session.scalar(select(func.count()).select_from(model))


def test_seed_creates_organization_departments_employees_and_demo_users(db_session):
    assert seed(db_session) is True

    assert _count(db_session, Organization) == 1
    assert _count(db_session, Department) >= 3
    assert 18 <= _count(db_session, Employee) <= 22
    assert _count(db_session, User) == len(DEMO_ROLES)

    managed = db_session.scalars(select(Employee).where(Employee.manager_id.is_not(None))).all()
    assert len(managed) == _count(db_session, Employee) - 1  # everyone but the director


def test_seed_has_one_demo_login_per_role(db_session):
    seed(db_session)
    for role in ("employee", "manager", "hr", "finance", "admin"):
        user = db_session.scalar(
            select(User).join(RoleAssignment).where(RoleAssignment.role == role)
        )
        assert user is not None, role
        assert user.status == "active"
        # Every demo user also has an employee record for "My profile"
        assert db_session.scalar(select(Employee).where(Employee.user_id == user.id))


def test_seed_twice_creates_no_duplicates(db_session):
    seed(db_session)
    counts = [_count(db_session, m) for m in (Organization, Department, Employee, User)]

    assert seed(db_session) is False
    assert [_count(db_session, m) for m in (Organization, Department, Employee, User)] == counts


def test_seed_uses_only_reserved_example_emails(db_session):
    seed(db_session)
    emails = db_session.scalars(select(User.email)).all()
    assert emails
    assert all(email.endswith(".example") for email in emails)


def test_br_gen_01_seeded_data_belongs_to_one_organization(db_session):
    seed(db_session)
    org_id = db_session.scalar(select(Organization.id))
    for model in (Department, Employee, User, RoleAssignment):
        org_ids = set(db_session.scalars(select(model.organization_id)).all())
        assert org_ids == {org_id}, model.__tablename__


def test_demo_logins_are_created_at_the_auth_provider_and_linked(db_session):
    provider = FakeAuthProvider(TEST_JWT_SECRET)
    seed(db_session)

    assert ensure_demo_logins(db_session, provider, "demo-password-from-env") == len(DEMO_ROLES)
    for user in db_session.scalars(select(User)).all():
        assert user.auth_user_id == provider.users[user.email][0]
        assert provider.users[user.email][1] == "demo-password-from-env"


def test_demo_logins_twice_creates_nothing_new(db_session):
    provider = FakeAuthProvider(TEST_JWT_SECRET)
    seed(db_session)
    ensure_demo_logins(db_session, provider, "pw-1")
    assert ensure_demo_logins(db_session, provider, "pw-1") == 0
    assert len(provider.users) == len(DEMO_ROLES)


def test_demo_logins_link_accounts_that_already_exist_at_the_provider(db_session):
    """E.g. after the app database was reset but the auth accounts were kept."""
    provider = FakeAuthProvider(TEST_JWT_SECRET)
    existing_id = provider.add_user("admin@atlas-demo.example", "pw-1")
    seed(db_session)

    ensure_demo_logins(db_session, provider, "pw-1")
    admin = db_session.scalar(select(User).where(User.email == "admin@atlas-demo.example"))
    assert admin.auth_user_id == existing_id


def test_seed_leave_creates_types_holidays_balances_and_requests(db_session):
    assert seed_leave(db_session) is False  # nothing to attach to yet
    seed(db_session)
    assert seed_leave(db_session, today=date(2026, 12, 9)) is True

    names = set(db_session.scalars(select(LeaveType.name)).all())
    assert {"Congé annuel", "Congé maladie", "Congé sans solde", "Congé exceptionnel"} <= names
    assert _count(db_session, PublicHoliday) >= 15  # filled in by the app, year by year
    assert _count(db_session, LeaveBalanceEntry) == 2 * _count(db_session, Employee)
    statuses = sorted(db_session.scalars(select(LeaveRequest.status)).all())
    assert statuses == ["APPROVED", "APPROVED", "SUBMITTED", "SUBMITTED"]
    # Every demo request counts working days only (BR-LEAVE-01): 5 days from a Monday
    assert {r.working_days for r in db_session.scalars(select(LeaveRequest))} <= {2, 5}

    assert seed_leave(db_session) is False
