import uuid
from datetime import date as Date

from pydantic import BaseModel, ConfigDict, Field

from app.modules.organizations.models import MAX_HOLIDAY_DAYS


class RestDays(BaseModel):
    # ISO weekdays: 1 = Monday … 7 = Sunday
    weekly_rest_days: list[int] = Field(max_length=6)


class HolidayIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    date: Date = Field(ge=Date(2000, 1, 1), le=Date(2100, 12, 31))
    name: str = Field(min_length=1, max_length=120)
    days: int = Field(default=1, ge=0, le=MAX_HOLIDAY_DAYS)  # 0: not observed
    yearly: bool = False
    estimated: bool = False


class Holiday(BaseModel):
    id: uuid.UUID
    date: Date
    name: str
    days: int
    yearly: bool
    estimated: bool
    # A Moroccan holiday, fixed or religious; none for one the company added
    kind: str | None
