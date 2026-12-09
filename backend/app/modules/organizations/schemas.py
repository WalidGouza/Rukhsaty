import uuid
from datetime import date as Date

from pydantic import BaseModel, ConfigDict, Field


class RestDays(BaseModel):
    # ISO weekdays: 1 = Monday … 7 = Sunday
    weekly_rest_days: list[int] = Field(max_length=6)


class HolidayIn(BaseModel):
    date: Date
    name: str = Field(min_length=1, max_length=120)


class Holiday(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    date: Date = Field(validation_alias="holiday_date")
    name: str
