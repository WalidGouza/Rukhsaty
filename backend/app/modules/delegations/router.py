import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.router import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.delegations import service
from app.modules.delegations.schemas import Colleague, Delegation, DelegationIn

router = APIRouter(prefix="/delegations", tags=["delegations"])

Db = Annotated[Session, Depends(get_db)]
Caller = Annotated[CurrentUser, Depends(get_current_user)]


@router.get("")
def list_delegations(db: Db, caller: Caller) -> list[Delegation]:
    return service.list_delegations(db, caller)


@router.get("/colleagues")
def list_colleagues(db: Db, caller: Caller) -> list[Colleague]:
    return service.list_colleagues(db, caller)


@router.post("", status_code=status.HTTP_201_CREATED)
def create(body: DelegationIn, db: Db, caller: Caller) -> Delegation:
    return service.create(db, caller, body)


@router.post("/{delegation_id}/cancel", status_code=status.HTTP_204_NO_CONTENT)
def cancel(delegation_id: uuid.UUID, db: Db, caller: Caller) -> None:
    service.cancel(db, caller, delegation_id)
