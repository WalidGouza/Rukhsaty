from sqlalchemy import CheckConstraint, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, OrganizationScoped

USER_STATUSES = ("invited", "active", "deactivated")


class User(OrganizationScoped, Base):
    """A login account. Deactivated, never deleted (BR-GEN-05)."""

    __tablename__ = "user"

    email: Mapped[str] = mapped_column(String(320))
    status: Mapped[str] = mapped_column(String(20))

    __table_args__ = (
        CheckConstraint(f"status IN {USER_STATUSES}", name="status"),
        # One login per email across all organizations (one identity at the auth provider)
        Index("uq_user_email_lower", func.lower(email), unique=True),
    )
