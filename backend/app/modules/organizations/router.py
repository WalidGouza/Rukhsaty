import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.router import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.organizations import service
from app.modules.organizations.schemas import Holiday, HolidayIn, RestDays

router = APIRouter(prefix="/organization", tags=["organization"])

Db = Annotated[Session, Depends(get_db)]
Caller = Annotated[CurrentUser, Depends(get_current_user)]


@router.get("/rest-days")
def get_rest_days(db: Db, caller: Caller) -> RestDays:
    return RestDays(weekly_rest_days=service.get_rest_days(db, caller))


@router.put("/rest-days")
def set_rest_days(body: RestDays, db: Db, caller: Caller) -> RestDays:
    return RestDays(weekly_rest_days=service.set_rest_days(db, caller, body.weekly_rest_days))


@router.get("/holidays")
def list_holidays(
    db: Db, caller: Caller, year: Annotated[int, Query(ge=2000, le=2100)]
) -> list[Holiday]:
    return [Holiday.model_validate(h) for h in service.list_holidays(db, caller, year)]


@router.post("/holidays", status_code=status.HTTP_201_CREATED)
def add_holiday(body: HolidayIn, db: Db, caller: Caller) -> Holiday:
    return Holiday.model_validate(service.add_holiday(db, caller, body))


@router.put("/holidays/{holiday_id}")
def update_holiday(holiday_id: uuid.UUID, body: HolidayIn, db: Db, caller: Caller) -> Holiday:
    return Holiday.model_validate(service.update_holiday(db, caller, holiday_id, body))


@router.delete("/holidays/{holiday_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_holiday(holiday_id: uuid.UUID, db: Db, caller: Caller) -> None:
    service.remove_holiday(db, caller, holiday_id)
