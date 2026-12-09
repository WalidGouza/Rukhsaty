import uuid
from datetime import date as Date

from pydantic import BaseModel


class Period(BaseModel):
    start_date: Date
    end_date: Date
    status: str  # one of leave.service.AVAILABILITY
    leave_type: str | None  # None when the viewer may not see it


class Person(BaseModel):
    id: uuid.UUID
    first_name: str
    last_name: str
    job_title: str | None
    department: str | None
    status: str  # summary for the period
    periods: list[Period]


class Range(BaseModel):
    start: Date
    end: Date


class MyView(BaseModel):
    range: Range
    manager: Person | None
    team: list[Person]


class AvailableBalance(BaseModel):
    leave_type: str
    available: float


class TeamMember(Person):
    balances: list[AvailableBalance]


class TeamView(BaseModel):
    range: Range
    members: list[TeamMember]
    pending_decisions: int


class OrgPerson(Person):
    manager_id: uuid.UUID | None
    manager: str | None
    active: bool


class Option(BaseModel):
    id: uuid.UUID
    name: str


class DepartmentCount(BaseModel):
    department: str | None
    count: int  # away today
    total: int  # active people


class OrganizationView(BaseModel):
    range: Range
    people: list[OrgPerson]
    away_today: list[DepartmentCount]
    departments: list[Option]
    managers: list[Option]
