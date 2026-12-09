import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.errors import DomainError, Forbidden
from app.modules.auth import service as auth_service
from app.modules.auth.service import CurrentUser
from app.modules.employees import repository
from app.modules.employees.models import ROLES, Employee
from app.modules.employees.schemas import Profile


class ProfileNotFound(DomainError):
    status_code = 404
    code = "profile_not_found"


def get_my_profile(session: Session, current_user: CurrentUser) -> Profile:
    org_id = current_user.organization_id
    employee = repository.get_employee_by_user(session, org_id, current_user.user_id)
    if employee is None:
        raise ProfileNotFound

    department = (
        repository.get_department(session, org_id, employee.department_id)
        if employee.department_id
        else None
    )
    manager = (
        repository.get_employee(session, org_id, employee.manager_id)
        if employee.manager_id
        else None
    )
    roles = repository.list_roles(session, org_id, current_user.user_id)
    return Profile(
        first_name=employee.first_name,
        last_name=employee.last_name,
        email=auth_service.get_email(session, current_user),
        department=department.name if department else None,
        manager=f"{manager.first_name} {manager.last_name}" if manager else None,
        roles=sorted(roles, key=ROLES.index),
    )


@dataclass(frozen=True)
class Actor:
    """The caller as other modules need it: their employee record and roles."""

    user_id: uuid.UUID
    organization_id: uuid.UUID
    employee: Employee
    roles: frozenset[str]

    def has_any(self, *roles: str) -> bool:
        return not self.roles.isdisjoint(roles)

    def require_any(self, *roles: str) -> None:
        if not self.has_any(*roles):
            raise Forbidden


def get_actor(session: Session, current_user: CurrentUser) -> Actor:
    org_id = current_user.organization_id
    employee = repository.get_employee_by_user(session, org_id, current_user.user_id)
    if employee is None:
        raise ProfileNotFound
    roles = repository.list_roles(session, org_id, current_user.user_id)
    return Actor(current_user.user_id, org_id, employee, frozenset(roles))


def get_employee(
    session: Session, organization_id: uuid.UUID, employee_id: uuid.UUID
) -> Employee | None:
    return repository.get_employee(session, organization_id, employee_id)


def get_employees(
    session: Session, organization_id: uuid.UUID, employee_ids: set[uuid.UUID]
) -> dict[uuid.UUID, Employee]:
    return {e.id: e for e in repository.list_employees(session, organization_id, employee_ids)}


def get_employees_by_user(
    session: Session, organization_id: uuid.UUID, user_ids: set[uuid.UUID]
) -> dict[uuid.UUID, Employee]:
    employees = repository.list_employees_by_user(session, organization_id, user_ids)
    return {e.user_id: e for e in employees if e.user_id}


def department_name(session: Session, employee: Employee) -> str | None:
    if employee.department_id is None:
        return None
    department = repository.get_department(
        session, employee.organization_id, employee.department_id
    )
    return department.name if department else None


def department_colleague_ids(session: Session, employee: Employee) -> list[uuid.UUID]:
    """Everyone else in the employee's department."""
    if employee.department_id is None:
        return []
    ids = repository.list_department_employee_ids(
        session, employee.organization_id, employee.department_id
    )
    return [i for i in ids if i != employee.id]


def find_approver(session: Session, employee: Employee) -> Employee | None:
    """BR-GEN-07: the employee's manager, or the first active manager above them.
    None means HR decides. shortcut: delegations don't exist yet (RUK-40)."""
    seen: set[uuid.UUID] = set()
    manager_id = employee.manager_id
    while manager_id and manager_id not in seen:
        seen.add(manager_id)
        manager = repository.get_employee(session, employee.organization_id, manager_id)
        if manager is None:
            return None
        if manager.status == "active":
            return manager
        manager_id = manager.manager_id
    return None


def full_name(employee: Employee) -> str:
    return f"{employee.first_name} {employee.last_name}"


def direct_reports(
    session: Session, manager: Employee, include_deactivated=False
) -> list[Employee]:
    reports = repository.list_reports(session, manager.organization_id, manager.id)
    return [e for e in reports if include_deactivated or e.status == "active"]


def team_peers(session: Session, employee: Employee) -> list[Employee]:
    """Active colleagues who share the employee's manager, the employee excluded (glossary: team)."""
    if employee.manager_id is None:
        return []
    peers = repository.list_reports(session, employee.organization_id, employee.manager_id)
    return [e for e in peers if e.id != employee.id and e.status == "active"]


def all_employees(session: Session, organization_id: uuid.UUID) -> list[Employee]:
    return repository.list_all_employees(session, organization_id)


def department_names(session: Session, organization_id: uuid.UUID) -> dict[uuid.UUID, str]:
    return {d.id: d.name for d in repository.list_departments(session, organization_id)}
