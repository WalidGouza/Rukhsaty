import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, OrganizationScoped

USER_STATUSES = ("invited", "active", "deactivated")


class User(OrganizationScoped, Base):
    """A login account. Deactivated, never deleted (BR-GEN-05)."""

    __tablename__ = "user"

    email: Mapped[str] = mapped_column(String(320))
    status: Mapped[str] = mapped_column(String(20))
    # The user's id at the auth provider (Supabase Auth); null until they have a login
    auth_user_id: Mapped[uuid.UUID | None] = mapped_column(unique=True)
    # Tokens issued up to this moment are refused (password reset, deactivation)
    sessions_valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(f"status IN {USER_STATUSES}", name="status"),
        # One login per email across all organizations (one identity at the auth provider)
        Index("uq_user_email_lower", func.lower(email), unique=True),
    )


class RevokedSession(OrganizationScoped, Base):
    """A logged-out session. Its token is refused even though it hasn't expired yet."""

    __tablename__ = "revoked_session"

    session_id: Mapped[uuid.UUID] = mapped_column(unique=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("user.id", ondelete="RESTRICT"), index=True
    )
    # shortcut: expired rows are never purged; add a cleanup job once the table grows
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
