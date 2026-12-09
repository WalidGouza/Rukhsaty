import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

import jwt
from sqlalchemy.orm import Session

from app.core.errors import DomainError, NotAuthenticated
from app.modules.auth import repository
from app.modules.auth.models import User
from app.modules.auth.provider import (
    AuthProviderUnavailable,
    InvalidProviderCredentials,
    SupabaseAuth,
    Tokens,
)
from app.modules.auth.rate_limit import RateLimiter


class InvalidCredentials(DomainError):
    status_code = 401
    code = "invalid_credentials"


class AccountInactive(DomainError):
    status_code = 403
    code = "account_inactive"


class TooManyAttempts(DomainError):
    status_code = 429
    code = "too_many_attempts"


class AuthUnavailable(DomainError):
    status_code = 503
    code = "auth_unavailable"


@dataclass(frozen=True)
class CurrentUser:
    """The authenticated caller. Every service call is scoped to organization_id."""

    user_id: uuid.UUID
    organization_id: uuid.UUID
    session_id: uuid.UUID
    session_expires_at: datetime


def login(
    session: Session,
    provider: SupabaseAuth,
    limiter: RateLimiter,
    *,
    email: str,
    password: str,
    client_ip: str,
) -> Tokens:
    email = email.strip().lower()
    if not limiter.allow(f"{client_ip}|{email}"):
        raise TooManyAttempts
    try:
        tokens = provider.password_sign_in(email, password)
    except InvalidProviderCredentials:
        raise InvalidCredentials from None
    except AuthProviderUnavailable:
        raise AuthUnavailable from None

    user = repository.get_user_by_auth_id(session, tokens.user_id)
    if user is None or user.status != "active":
        # Never hand out a session the app would refuse anyway (BR-GEN-05)
        _sign_out_quietly(provider, tokens.access_token)
        raise InvalidCredentials if user is None else AccountInactive
    return tokens


def authenticate(session: Session, jwt_secret: str, access_token: str | None) -> CurrentUser:
    """Checks the token's signature and expiry, that its session wasn't logged out, and that
    the user is still active."""
    if not access_token:
        raise NotAuthenticated
    try:
        claims = jwt.decode(
            access_token,
            jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
            options={"require": ["exp", "sub", "session_id"]},
        )
        auth_user_id = uuid.UUID(claims["sub"])
        session_id = uuid.UUID(claims["session_id"])
    except jwt.InvalidTokenError, ValueError:
        raise NotAuthenticated from None

    if repository.is_session_revoked(session, session_id):
        raise NotAuthenticated
    user = repository.get_user_by_auth_id(session, auth_user_id)
    if user is None or user.status != "active":
        raise NotAuthenticated
    return CurrentUser(
        user_id=user.id,
        organization_id=user.organization_id,
        session_id=session_id,
        session_expires_at=datetime.fromtimestamp(claims["exp"], tz=UTC),
    )


def logout(
    session: Session, provider: SupabaseAuth, current_user: CurrentUser, access_token: str
) -> None:
    # Revoked locally first: logout works even if the auth provider is unreachable
    repository.add_revoked_session(
        session,
        organization_id=current_user.organization_id,
        user_id=current_user.user_id,
        session_id=current_user.session_id,
        expires_at=current_user.session_expires_at,
    )
    session.commit()
    _sign_out_quietly(provider, access_token)


def _sign_out_quietly(provider: SupabaseAuth, access_token: str) -> None:
    try:
        provider.sign_out(access_token)
    except AuthProviderUnavailable:
        pass  # the token still dies at expiry; locally revoked sessions are refused already


def get_email(session: Session, current_user: CurrentUser) -> str:
    """The caller's login email, for other modules (they never read the user table directly)."""
    user = repository.get_user(session, current_user.organization_id, current_user.user_id)
    if user is None:
        raise NotAuthenticated
    return user.email


class EmailTaken(DomainError):
    status_code = 409
    code = "email_taken"


def create_invited_user(session: Session, organization_id: uuid.UUID, email: str) -> uuid.UUID:
    """An account that can't log in yet: the invitation (RUK-22/23) lets them set a password."""
    if repository.email_taken(session, email):
        raise EmailTaken
    user = User(organization_id=organization_id, email=email, status="invited")
    session.add(user)
    session.flush()
    return user.id


def get_emails(
    session: Session, organization_id: uuid.UUID, user_ids: set[uuid.UUID]
) -> dict[uuid.UUID, str]:
    return repository.get_emails(session, organization_id, user_ids)
