from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.modules.auth import service as auth_service
from app.modules.auth.service import CurrentUser
from app.modules.employees import repository
from app.modules.employees.models import ROLES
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
