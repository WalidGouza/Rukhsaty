import uuid

from sqlalchemy import select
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
