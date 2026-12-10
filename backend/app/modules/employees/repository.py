import uuid

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.modules.employees.models import Department, Employee, RoleAssignment


def get_employee_by_user(
    session: Session, organization_id: uuid.UUID, user_id: uuid.UUID
) -> Employee | None:
    return session.scalar(
        select(Employee).where(
            Employee.organization_id == organization_id, Employee.user_id == user_id
        )
    )


def get_employee(
    session: Session, organization_id: uuid.UUID, employee_id: uuid.UUID
) -> Employee | None:
    return session.scalar(
        select(Employee).where(
            Employee.organization_id == organization_id, Employee.id == employee_id
        )
    )


def get_department(
    session: Session, organization_id: uuid.UUID, department_id: uuid.UUID
) -> Department | None:
    return session.scalar(
        select(Department).where(
            Department.organization_id == organization_id, Department.id == department_id
        )
    )


def list_roles(session: Session, organization_id: uuid.UUID, user_id: uuid.UUID) -> list[str]:
    return list(
        session.scalars(
            select(RoleAssignment.role).where(
                RoleAssignment.organization_id == organization_id,
                RoleAssignment.user_id == user_id,
            )
        )
    )


def list_role_assignments(
    session: Session,
    organization_id: uuid.UUID,
    *,
    user_ids: set[uuid.UUID] | None = None,
    role: str | None = None,
    for_update=False,
) -> list[RoleAssignment]:
    query = select(RoleAssignment).where(RoleAssignment.organization_id == organization_id)
    if user_ids is not None:
        query = query.where(RoleAssignment.user_id.in_(user_ids))
    if role is not None:
        query = query.where(RoleAssignment.role == role)
    if for_update:
        # A stable order, so two callers locking the same rows can't deadlock
        query = query.order_by(RoleAssignment.id).with_for_update()
    return list(session.scalars(query))


def list_employees(
    session: Session, organization_id: uuid.UUID, employee_ids: set[uuid.UUID]
) -> list[Employee]:
    if not employee_ids:
        return []
    return list(
        session.scalars(
            select(Employee).where(
                Employee.organization_id == organization_id, Employee.id.in_(employee_ids)
            )
        )
    )


def list_employees_by_user(
    session: Session, organization_id: uuid.UUID, user_ids: set[uuid.UUID]
) -> list[Employee]:
    if not user_ids:
        return []
    return list(
        session.scalars(
            select(Employee).where(
                Employee.organization_id == organization_id, Employee.user_id.in_(user_ids)
            )
        )
    )


def list_department_employee_ids(
    session: Session, organization_id: uuid.UUID, department_id: uuid.UUID
) -> list[uuid.UUID]:
    return list(
        session.scalars(
            select(Employee.id).where(
                Employee.organization_id == organization_id,
                Employee.department_id == department_id,
            )
        )
    )


def list_all_employees(session: Session, organization_id: uuid.UUID) -> list[Employee]:
    return list(
        session.scalars(
            select(Employee)
            .where(Employee.organization_id == organization_id)
            .order_by(Employee.last_name, Employee.first_name)
        )
    )


def list_reports(
    session: Session, organization_id: uuid.UUID, manager_id: uuid.UUID
) -> list[Employee]:
    return list(
        session.scalars(
            select(Employee)
            .where(Employee.organization_id == organization_id, Employee.manager_id == manager_id)
            .order_by(Employee.last_name, Employee.first_name)
        )
    )


def list_departments(session: Session, organization_id: uuid.UUID) -> list[Department]:
    return list(
        session.scalars(
            select(Department)
            .where(Department.organization_id == organization_id)
            .order_by(Department.name)
        )
    )


def get_department_by_name(
    session: Session, organization_id: uuid.UUID, name: str
) -> Department | None:
    return session.scalar(
        select(Department).where(
            Department.organization_id == organization_id, Department.name == name
        )
    )


def has_active_employees(
    session: Session, organization_id: uuid.UUID, department_id: uuid.UUID
) -> bool:
    return bool(
        session.scalar(
            select(
                exists().where(
                    Employee.organization_id == organization_id,
                    Employee.department_id == department_id,
                    Employee.status == "active",
                )
            )
        )
    )
