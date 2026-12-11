import uuid
from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.errors import DomainError, Forbidden
from app.modules.audit import service as audit
from app.modules.auth import service as auth_service
from app.modules.auth.models import User
from app.modules.auth.service import CurrentUser
from app.modules.employees import repository
from app.modules.employees.models import ROLES, Department, Employee, RoleAssignment
from app.modules.employees.schemas import EmployeeCreate, EmployeeIn, EmployeeRecord, Profile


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
        job_title=employee.job_title,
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


def get_roles(session: Session, organization_id: uuid.UUID, user_id: uuid.UUID) -> set[str]:
    return set(repository.list_roles(session, organization_id, user_id))


def set_roles(
    session: Session, organization_id: uuid.UUID, user_id: uuid.UUID, roles: set[str]
) -> None:
    """The caller checks permissions and writes the audit entry."""
    current = repository.list_role_assignments(session, organization_id, user_ids={user_id})
    for assignment in current:
        if assignment.role not in roles:
            session.delete(assignment)
    session.add_all(
        RoleAssignment(organization_id=organization_id, user_id=user_id, role=role)
        for role in sorted(roles - {a.role for a in current})
    )


def lock_users_with_role(session: Session, organization_id: uuid.UUID, role: str) -> set[uuid.UUID]:
    assignments = repository.list_role_assignments(
        session, organization_id, role=role, for_update=True
    )
    return {a.user_id for a in assignments}


def users_with_role(session: Session, organization_id: uuid.UUID, role: str) -> set[uuid.UUID]:
    assignments = repository.list_role_assignments(session, organization_id, role=role)
    return {a.user_id for a in assignments}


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


def department_of(session: Session, employee: Employee) -> Department | None:
    if employee.department_id is None:
        return None
    return repository.get_department(session, employee.organization_id, employee.department_id)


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
    None means HR decides. A delegate may stand in for them: see the delegations module."""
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


# --- People management (RUK-25): HR and Admin only, every change audited (BR-GEN-02) ---

PEOPLE_ROLES = ("hr", "admin")
_EDITABLE = ("first_name", "last_name", "job_title", "department_id", "manager_id", "hire_date")


class DepartmentNotFound(DomainError):
    status_code = 404
    code = "department_not_found"


class DepartmentExists(DomainError):
    status_code = 409
    code = "department_exists"


class DepartmentNotEmpty(DomainError):
    status_code = 409
    code = "department_not_empty"


class EmployeeNotFound(DomainError):
    status_code = 404
    code = "employee_not_found"


class InvalidDepartment(DomainError):
    status_code = 422
    code = "invalid_department"


class InvalidManager(DomainError):
    status_code = 422
    code = "invalid_manager"


class ManagerIsSelf(DomainError):
    status_code = 422
    code = "manager_is_self"


class ManagementLoop(DomainError):
    status_code = 422
    code = "management_loop"


def _audit(session, current_user, action, entity, *, old=None, new=None) -> None:
    audit.record(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action=action,
        entity_type=entity.__tablename__,
        entity_id=entity.id,
        old=old,
        new=new,
    )


def _require_people_role(session: Session, current_user: CurrentUser) -> None:
    get_actor(session, current_user).require_any(*PEOPLE_ROLES)


def _get_department(session, org_id, department_id) -> Department:
    department = repository.get_department(session, org_id, department_id)
    if department is None:
        raise DepartmentNotFound
    return department


def _check_department_name_free(session, org_id, name, department_id=None) -> None:
    existing = repository.get_department_by_name(session, org_id, name)
    if existing and existing.id != department_id:
        raise DepartmentExists


def list_departments(
    session: Session, current_user: CurrentUser, include_archived: bool = False
) -> list[Department]:
    _require_people_role(session, current_user)
    departments = repository.list_departments(session, current_user.organization_id)
    return [d for d in departments if include_archived or not d.archived]


def create_department(session: Session, current_user: CurrentUser, name: str) -> Department:
    _require_people_role(session, current_user)
    org_id = current_user.organization_id
    _check_department_name_free(session, org_id, name)
    department = Department(organization_id=org_id, name=name)
    session.add(department)
    session.flush()
    _audit(session, current_user, "department.created", department, new={"name": name})
    session.commit()
    return department


def rename_department(
    session: Session, current_user: CurrentUser, department_id: uuid.UUID, name: str
) -> Department:
    _require_people_role(session, current_user)
    org_id = current_user.organization_id
    department = _get_department(session, org_id, department_id)
    if department.name != name:
        _check_department_name_free(session, org_id, name, department.id)
        old = {"name": department.name}
        department.name = name
        _audit(session, current_user, "department.renamed", department, old=old, new={"name": name})
        session.commit()
    return department


def set_max_absent(
    session: Session, current_user: CurrentUser, department_id: uuid.UUID, max_absent: int | None
) -> Department:
    """The department's coverage threshold (BR-LEAVE-12): HR only."""
    get_actor(session, current_user).require_any("hr")
    department = _get_department(session, current_user.organization_id, department_id)
    if department.max_absent != max_absent:
        old = {"max_absent": department.max_absent}
        department.max_absent = max_absent
        _audit(
            session,
            current_user,
            "department.max_absent_changed",
            department,
            old=old,
            new={"max_absent": max_absent},
        )
        session.commit()
    return department


def archive_department(
    session: Session, current_user: CurrentUser, department_id: uuid.UUID
) -> Department:
    """Refused while active employees are still in it: HR moves them first."""
    _require_people_role(session, current_user)
    org_id = current_user.organization_id
    department = _get_department(session, org_id, department_id)
    if not department.archived:
        if repository.has_active_employees(session, org_id, department.id):
            raise DepartmentNotEmpty
        department.archived = True
        _audit(
            session,
            current_user,
            "department.archived",
            department,
            old={"archived": False},
            new={"archived": True},
        )
        session.commit()
    return department


def _record(employee: Employee, user: User | None, roles: set[str]) -> EmployeeRecord:
    return EmployeeRecord(
        id=employee.id,
        first_name=employee.first_name,
        last_name=employee.last_name,
        job_title=employee.job_title,
        department_id=employee.department_id,
        manager_id=employee.manager_id,
        hire_date=employee.hire_date,
        status=employee.status,
        email=user.email if user else None,
        account=user.status if user else None,
        roles=sorted(roles, key=ROLES.index),
    )


def list_people(session: Session, current_user: CurrentUser) -> list[EmployeeRecord]:
    _require_people_role(session, current_user)
    org_id = current_user.organization_id
    people = repository.list_all_employees(session, org_id)
    user_ids = {e.user_id for e in people if e.user_id}
    users = auth_service.get_users(session, org_id, user_ids)
    roles: defaultdict[uuid.UUID | None, set[str]] = defaultdict(set)
    for a in repository.list_role_assignments(session, org_id, user_ids=user_ids):
        roles[a.user_id].add(a.role)
    return [_record(e, users.get(e.user_id), roles[e.user_id]) for e in people]


def _check_department(session, org_id, department_id, current_id) -> None:
    if department_id is None or department_id == current_id:
        return  # unchanged: an employee may stay in a department archived since
    department = repository.get_department(session, org_id, department_id)
    if department is None or department.archived:
        raise InvalidDepartment


def _check_manager(session, org_id, manager_id, employee: Employee | None) -> None:
    """AC3: an active employee of the same organization, not the employee, and no loop."""
    if manager_id is None or (employee and manager_id == employee.manager_id):
        return
    if employee and manager_id == employee.id:
        raise ManagerIsSelf
    manager = repository.get_employee(session, org_id, manager_id)
    if manager is None or manager.status != "active":
        raise InvalidManager
    if employee is None:
        return  # a new employee has no reports, so no loop is possible
    seen: set[uuid.UUID] = set()
    current: Employee | None = manager
    while current and current.manager_id and current.id not in seen:
        if current.manager_id == employee.id:
            raise ManagementLoop
        seen.add(current.id)
        current = repository.get_employee(session, org_id, current.manager_id)


def _snapshot(employee: Employee) -> dict:
    return {field: getattr(employee, field) for field in _EDITABLE}


def create_employee(
    session: Session, current_user: CurrentUser, body: EmployeeCreate
) -> EmployeeRecord:
    _require_people_role(session, current_user)
    org_id = current_user.organization_id
    _check_department(session, org_id, body.department_id, None)
    _check_manager(session, org_id, body.manager_id, None)
    user = None
    roles: set[str] = set()
    if body.email:
        user = auth_service.create_invited_user(session, org_id, body.email)
        roles = {"employee"}
        set_roles(session, org_id, user.id, roles)
    employee = Employee(
        organization_id=org_id,
        user_id=user.id if user else None,
        status="active",
        **body.model_dump(include=set(_EDITABLE)),
    )
    session.add(employee)
    session.flush()
    _audit(
        session,
        current_user,
        "employee.created",
        employee,
        new={**_snapshot(employee), "email": body.email},
    )
    session.commit()
    return _record(employee, user, roles)


def update_employee(
    session: Session, current_user: CurrentUser, employee_id: uuid.UUID, body: EmployeeIn
) -> EmployeeRecord:
    _require_people_role(session, current_user)
    org_id = current_user.organization_id
    employee = repository.get_employee(session, org_id, employee_id)
    if employee is None:
        raise EmployeeNotFound
    _check_department(session, org_id, body.department_id, employee.department_id)
    _check_manager(session, org_id, body.manager_id, employee)
    old = _snapshot(employee)
    new = body.model_dump(include=set(_EDITABLE))
    changed = [field for field in _EDITABLE if old[field] != new[field]]
    if changed:
        for field in changed:
            setattr(employee, field, new[field])
        _audit(
            session,
            current_user,
            "employee.changed",
            employee,
            old={f: old[f] for f in changed},
            new={f: new[f] for f in changed},
        )
        session.commit()
    if employee.user_id is None:
        return _record(employee, None, set())
    return _record(
        employee,
        auth_service.get_user(session, org_id, employee.user_id),
        get_roles(session, org_id, employee.user_id),
    )
