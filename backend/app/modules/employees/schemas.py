import uuid
from datetime import date as Date

from pydantic import BaseModel, ConfigDict, Field


class Profile(BaseModel):
    first_name: str
    last_name: str
    job_title: str | None
    email: str
    department: str | None
    manager: str | None
    roles: list[str]


class DepartmentIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)


class MaxAbsentIn(BaseModel):
    max_absent: int | None = Field(ge=0, le=1000)  # None: no warning


class Department(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    archived: bool
    max_absent: int | None


class EmployeeIn(BaseModel):
    """What HR edits on an employee record. Status changes are RUK-27."""

    model_config = ConfigDict(str_strip_whitespace=True)

    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    job_title: str | None = Field(default=None, max_length=120)
    department_id: uuid.UUID | None = None
    manager_id: uuid.UUID | None = None
    hire_date: Date


class EmployeeCreate(EmployeeIn):
    # Optional: with an email, the employee gets an account in status invited
    email: str | None = Field(default=None, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class EmployeeRecord(BaseModel):
    id: uuid.UUID
    first_name: str
    last_name: str
    job_title: str | None
    department_id: uuid.UUID | None
    manager_id: uuid.UUID | None
    hire_date: Date
    status: str
    email: str | None
    # The login account: invited, active or deactivated; none without an account
    account: str | None
    roles: list[str]
