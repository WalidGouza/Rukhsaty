import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.accounts import service
from app.modules.accounts.schemas import (
    Invitation,
    InviteIn,
    LinkInfo,
    ResetRequestIn,
    RolesIn,
    SetPasswordIn,
    TokenIn,
)
from app.modules.auth.router import get_current_user, set_session_cookie
from app.modules.auth.service import CurrentUser

router = APIRouter(tags=["accounts"])

Db = Annotated[Session, Depends(get_db)]
Caller = Annotated[CurrentUser, Depends(get_current_user)]
NO_CONTENT = status.HTTP_204_NO_CONTENT


# HR and Admin
@router.post("/employees/{employee_id}/invitation", status_code=status.HTTP_201_CREATED)
def invite(
    employee_id: uuid.UUID, body: InviteIn, request: Request, db: Db, caller: Caller
) -> Invitation:
    state = request.app.state
    return service.invite(db, state.settings, state.mailer, caller, employee_id, body)


@router.put("/employees/{employee_id}/roles", status_code=NO_CONTENT)
def change_roles(employee_id: uuid.UUID, body: RolesIn, db: Db, caller: Caller) -> None:
    service.change_roles(db, caller, employee_id, set(body.roles))


@router.post("/employees/{employee_id}/deactivate", status_code=NO_CONTENT)
def deactivate(employee_id: uuid.UUID, db: Db, caller: Caller) -> None:
    service.deactivate(db, caller, employee_id)


@router.post("/employees/{employee_id}/reactivate", status_code=NO_CONTENT)
def reactivate(employee_id: uuid.UUID, db: Db, caller: Caller) -> None:
    service.reactivate(db, caller, employee_id)


# Holders of a link: not signed in
@router.post("/auth/invitation/check")
def check_invitation(body: TokenIn, db: Db) -> LinkInfo:
    return LinkInfo(email=service.check_link(db, "invitation", body.token))


@router.post("/auth/invitation/accept", status_code=NO_CONTENT)
def accept_invitation(body: SetPasswordIn, request: Request, response: Response, db: Db) -> None:
    tokens = service.accept_invitation(
        db, request.app.state.auth_provider, body.token, body.password
    )
    if tokens:
        set_session_cookie(request, response, tokens)


def _send_reset(state, email: str) -> None:
    with Session(state.engine) as session:
        service.send_password_reset(session, state.settings, state.mailer, email)


@router.post("/auth/password-reset", status_code=NO_CONTENT)
def request_reset(body: ResetRequestIn, request: Request, background: BackgroundTasks) -> None:
    """Always the same answer, whether or not the account exists."""
    state = request.app.state
    if state.reset_limiter.allow(body.email.strip().lower()):
        background.add_task(_send_reset, state, body.email)


@router.post("/auth/password-reset/check")
def check_reset(body: TokenIn, db: Db) -> LinkInfo:
    return LinkInfo(email=service.check_link(db, "password_reset", body.token))


@router.post("/auth/password-reset/confirm", status_code=NO_CONTENT)
def confirm_reset(body: SetPasswordIn, request: Request, db: Db) -> None:
    service.reset_password(db, request.app.state.auth_provider, body.token, body.password)
