import uuid
from datetime import datetime

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.modules.auth.models import RevokedSession, User


# Identity lookups: these resolve who the caller is, before any organization is known.
def get_user_by_auth_id(session: Session, auth_user_id: uuid.UUID) -> User | None:
    return session.scalar(select(User).where(User.auth_user_id == auth_user_id))


def is_session_revoked(session: Session, session_id: uuid.UUID) -> bool:
    return bool(session.scalar(select(exists().where(RevokedSession.session_id == session_id))))


def add_revoked_session(
    session: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    expires_at: datetime,
) -> None:
    session.add(
        RevokedSession(
            organization_id=organization_id,
            user_id=user_id,
            session_id=session_id,
            expires_at=expires_at,
        )
    )


def get_user(session: Session, organization_id: uuid.UUID, user_id: uuid.UUID) -> User | None:
    return session.scalar(
        select(User).where(User.organization_id == organization_id, User.id == user_id)
    )


def email_taken(session: Session, email: str) -> bool:
    # Emails are unique across organizations (one identity at the auth provider)
    return bool(session.scalar(select(exists().where(func.lower(User.email) == email.lower()))))


def get_user_by_email(session: Session, email: str) -> User | None:
    # Identity lookup: no organization is known yet (password reset)
    return session.scalar(select(User).where(func.lower(User.email) == email.lower()))


def list_users(
    session: Session, organization_id: uuid.UUID, user_ids: set[uuid.UUID]
) -> list[User]:
    if not user_ids:
        return []
    return list(
        session.scalars(
            select(User).where(User.organization_id == organization_id, User.id.in_(user_ids))
        )
    )
