import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, OrganizationScoped


class Notification(OrganizationScoped, Base):
    """Something one user should know (RUK-43)."""

    __tablename__ = "notification"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user.id", ondelete="RESTRICT"))
    kind: Mapped[str] = mapped_column(String(40))
    # What it is about, such as a leave request. The kind says which table.
    entity_id: Mapped[uuid.UUID] = mapped_column(index=True)
    # What to show, as it was then: only what this user may see
    data: Mapped[dict[str, Any]] = mapped_column(JSONB)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (Index("ix_notification_user_id_created_at", "user_id", "created_at"),)
