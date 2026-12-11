import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.router import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.notifications import service
from app.modules.notifications.schemas import Notifications

router = APIRouter(prefix="/notifications", tags=["notifications"])

Db = Annotated[Session, Depends(get_db)]
Caller = Annotated[CurrentUser, Depends(get_current_user)]


@router.get("")
def list_mine(db: Db, caller: Caller) -> Notifications:
    return service.list_mine(db, caller)


@router.post("/read-all", status_code=status.HTTP_204_NO_CONTENT)
def mark_all_read(db: Db, caller: Caller) -> None:
    service.mark_all_read(db, caller)


@router.post("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_read(notification_id: uuid.UUID, db: Db, caller: Caller) -> None:
    service.mark_read(db, caller, notification_id)
