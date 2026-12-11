import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.router import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.employees import service
from app.modules.employees.schemas import (
    Department,
    DepartmentIn,
    EmployeeCreate,
    EmployeeIn,
    EmployeeRecord,
    MaxAbsentIn,
    Profile,
)

router = APIRouter(tags=["employees"])

Db = Annotated[Session, Depends(get_db)]
Caller = Annotated[CurrentUser, Depends(get_current_user)]


@router.get("/me")
def my_profile(db: Db, current_user: Caller) -> Profile:
    return service.get_my_profile(db, current_user)


# Departments (RUK-25)
@router.get("/departments")
def list_departments(db: Db, caller: Caller, include_archived: bool = False) -> list[Department]:
    departments = service.list_departments(db, caller, include_archived)
    return [Department.model_validate(d) for d in departments]


@router.post("/departments", status_code=status.HTTP_201_CREATED)
def create_department(body: DepartmentIn, db: Db, caller: Caller) -> Department:
    return Department.model_validate(service.create_department(db, caller, body.name))


@router.put("/departments/{department_id}")
def rename_department(
    department_id: uuid.UUID, body: DepartmentIn, db: Db, caller: Caller
) -> Department:
    return Department.model_validate(
        service.rename_department(db, caller, department_id, body.name)
    )


@router.put("/departments/{department_id}/max-absent")
def set_max_absent(
    department_id: uuid.UUID, body: MaxAbsentIn, db: Db, caller: Caller
) -> Department:
    return Department.model_validate(
        service.set_max_absent(db, caller, department_id, body.max_absent)
    )


@router.post("/departments/{department_id}/archive")
def archive_department(department_id: uuid.UUID, db: Db, caller: Caller) -> Department:
    return Department.model_validate(service.archive_department(db, caller, department_id))


# Employees (RUK-25)
@router.get("/employees")
def list_employees(db: Db, caller: Caller) -> list[EmployeeRecord]:
    return service.list_people(db, caller)


@router.post("/employees", status_code=status.HTTP_201_CREATED)
def create_employee(body: EmployeeCreate, db: Db, caller: Caller) -> EmployeeRecord:
    return service.create_employee(db, caller, body)


@router.put("/employees/{employee_id}")
def update_employee(
    employee_id: uuid.UUID, body: EmployeeIn, db: Db, caller: Caller
) -> EmployeeRecord:
    return service.update_employee(db, caller, employee_id, body)
