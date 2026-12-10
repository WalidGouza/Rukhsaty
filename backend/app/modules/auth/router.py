from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth import service
from app.modules.auth.provider import Tokens
from app.modules.auth.service import CurrentUser

SESSION_COOKIE = "rukhsaty_session"

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


def get_current_user(request: Request, db: Annotated[Session, Depends(get_db)]) -> CurrentUser:
    """Dependency for every authenticated endpoint."""
    token = request.cookies.get(SESSION_COOKIE)
    return service.authenticate(db, request.app.state.settings.auth_jwt_secret, token)


def set_session_cookie(request: Request, response: Response, tokens: Tokens) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        tokens.access_token,
        max_age=tokens.expires_in,
        httponly=True,
        samesite="lax",
        secure=request.app.state.settings.secure_cookies,
        path="/",
    )


@router.post("/login", status_code=status.HTTP_204_NO_CONTENT)
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    tokens = service.login(
        db,
        request.app.state.auth_provider,
        request.app.state.login_limiter,
        email=body.email,
        password=body.password,
        client_ip=request.client.host if request.client else "unknown",
    )
    set_session_cookie(request, response, tokens)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
) -> None:
    service.logout(
        db, request.app.state.auth_provider, current_user, request.cookies[SESSION_COOKIE]
    )
    response.delete_cookie(SESSION_COOKIE, path="/")


@router.get("/session", status_code=status.HTTP_204_NO_CONTENT)
def check_session(_: Annotated[CurrentUser, Depends(get_current_user)]) -> None:
    """204 when the caller has a valid session, 401 otherwise."""
