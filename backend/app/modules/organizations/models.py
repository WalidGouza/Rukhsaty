from datetime import date
from typing import Any

from sqlalchemy import CheckConstraint, String, UniqueConstraint, false
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, OrganizationScoped

MAX_HOLIDAY_DAYS = 5


class Organization(Base):
    """A tenant. The one table without organization_id: it is the organization."""

    __tablename__ = "organization"

    name: Mapped[str] = mapped_column(String(200))
    email_domains: Mapped[list[str]] = mapped_column(ARRAY(String(253)), server_default="{}")
    timezone: Mapped[str] = mapped_column(String(64), server_default="Africa/Casablanca")
    default_currency: Mapped[str] = mapped_column(String(3), server_default="MAD")
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")


class PublicHoliday(OrganizationScoped, Base):
    __tablename__ = "public_holiday"

    holiday_date: Mapped[date] = mapped_column("date")
    name: Mapped[str] = mapped_column(String(120))
    # Consecutive days off from that date, the company's choice. 0: not observed
    days: Mapped[int] = mapped_column(default=1, server_default="1")
    # The same holiday across years: a default's key (holidays.py), or a generated one for a
    # holiday the company repeats every year. None: once only
    series: Mapped[str | None] = mapped_column(String(40))
    # A religious date HR has not confirmed yet
    estimated: Mapped[bool] = mapped_column(default=False, server_default=false())

    __table_args__ = (
        UniqueConstraint("organization_id", "series", "date"),
        CheckConstraint(f"days BETWEEN 0 AND {MAX_HOLIDAY_DAYS}", name="days"),
    )
