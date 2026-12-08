from typing import Any

from sqlalchemy import String
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Organization(Base):
    """A tenant. The one table without organization_id: it is the organization."""

    __tablename__ = "organization"

    name: Mapped[str] = mapped_column(String(200))
    email_domains: Mapped[list[str]] = mapped_column(ARRAY(String(253)), server_default="{}")
    timezone: Mapped[str] = mapped_column(String(64), server_default="Africa/Casablanca")
    default_currency: Mapped[str] = mapped_column(String(3), server_default="MAD")
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
