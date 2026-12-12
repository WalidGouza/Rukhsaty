import uuid
from datetime import date as Date
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class LeaveTypeIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=80)
    uses_balance: bool
    is_annual: bool = False
    accrual_days_per_month: Decimal | None = Field(default=None, ge=0, le=31, multiple_of=0.5)
    carry_over_limit: Decimal | None = Field(default=None, ge=0, le=366, multiple_of=0.5)
    half_days_allowed: bool = True
    requires_document: bool = False
    document_above_days: int | None = Field(default=None, ge=1, le=365)  # None: always
    fixed_days_per_event: Decimal | None = Field(default=None, gt=0, le=366, multiple_of=0.5)
    backdating_limit_days: int = Field(default=0, ge=0, le=365)

    @model_validator(mode="after")
    def _consistent(self):
        if self.is_annual and not self.uses_balance:
            raise ValueError("annual leave uses a balance")
        if not self.requires_document:
            self.document_above_days = None
        return self


class LeaveType(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    uses_balance: bool
    is_annual: bool
    accrual_days_per_month: float | None
    carry_over_limit: float | None
    half_days_allowed: bool
    requires_document: bool
    document_above_days: int | None
    fixed_days_per_event: float | None
    backdating_limit_days: int
    archived: bool
    to_verify: bool


class RequestIn(BaseModel):
    leave_type_id: uuid.UUID
    start_date: Date
    end_date: Date
    start_half: bool = False  # starts in the afternoon
    end_half: bool = False  # ends at noon
    reason: str | None = Field(default=None, max_length=500)


class Preview(BaseModel):
    working_days: float


class Request(BaseModel):
    id: uuid.UUID
    leave_type_id: uuid.UUID
    leave_type: str
    start_date: Date
    end_date: Date
    start_half: bool
    end_half: bool
    working_days: float
    status: str
    reason: str | None
    has_document: bool
    decision_comment: str | None
    decided_at: datetime | None
    created_at: datetime


class HistoryEntry(BaseModel):
    action: str
    actor: str | None
    old_status: str | None
    new_status: str | None
    comment: str | None
    at: datetime


class CoverageDay(BaseModel):
    """A day with more people absent than the department allows (BR-LEAVE-12)."""

    day: Date
    absent: list[str]  # the requester included


class InboxItem(BaseModel):
    request: Request
    employee: str
    department: str | None
    available_after_approval: float | None  # None: the type has no balance
    absent_colleagues: list[str]
    max_absent: int | None  # the department's threshold
    coverage: list[CoverageDay]  # only days above it


class ApprovedItem(BaseModel):
    request: Request
    employee: str


class RegisterRow(BaseModel):
    employee: str
    department: str | None
    start_date: Date
    end_date: Date
    start_half: bool
    end_half: bool
    working_days: float
    approved_on: Date
    cancelled: bool
    short_notice: bool  # approved less than 30 days before it starts


class CarriedOver(BaseModel):
    employee: str
    department: str | None
    days: float


class Register(BaseModel):
    """The year's annual leave: the departure list is the rows that aren't cancelled."""

    rows: list[RegisterRow]
    carried_over: list[CarriedOver]


class BalanceEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: str
    days: float
    reason: str | None
    created_at: datetime


class Balance(BaseModel):
    leave_type_id: uuid.UUID
    leave_type: str
    uses_balance: bool
    carried_over: float  # left at the end of the year before (BR-LEAVE-07)
    opening: float
    accrued: float
    adjustments: float
    approved: float
    pending: float
    reserved_later: float  # already held by leave in a later year
    available: float | None  # None for types without a balance: only days taken count
    entries: list[BalanceEntry]


class OpeningBalanceIn(BaseModel):
    employee_id: uuid.UUID
    leave_type_id: uuid.UUID
    period: int = Field(ge=2000, le=2100)
    days: Decimal = Field(ge=0, le=366, multiple_of=0.5)
    reason: str | None = Field(default=None, max_length=500)


class AdjustmentIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    employee_id: uuid.UUID
    leave_type_id: uuid.UUID
    days: Decimal = Field(ge=-366, le=366, multiple_of=0.5)
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("days")
    @classmethod
    def _not_zero(cls, days: Decimal) -> Decimal:
        if not days:
            raise ValueError("zero days")
        return days


class AccrualIn(BaseModel):
    month: str = Field(pattern=r"^20\d\d-(0[1-9]|1[0-2])$")


class AccrualResult(BaseModel):
    added: int


class OldDays(BaseModel):
    employee_id: uuid.UUID
    leave_type_id: uuid.UUID
    employee: str
    leave_type: str
    old_days: float  # earned two years ago or more, not taken yet
    carried_over: float  # earned before this year, not taken yet
    carry_over_limit: float | None


class DecisionIn(BaseModel):
    comment: str | None = Field(default=None, max_length=1000)


class HrCancelIn(BaseModel):
    reason: str = Field(max_length=1000)
