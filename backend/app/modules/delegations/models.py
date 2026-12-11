import uuid
from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, false
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, OrganizationScoped


class Delegation(OrganizationScoped, Base):
    """Someone who approves in place of an absent manager, for a range of dates (BR-GEN-07)."""

    __tablename__ = "delegation"

    manager_employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employee.id", ondelete="RESTRICT"), index=True
    )
    delegate_employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employee.id", ondelete="RESTRICT")
    )
    start_date: Mapped[date]
    end_date: Mapped[date]
    # Cancelled, never deleted
    cancelled: Mapped[bool] = mapped_column(default=False, server_default=false())

    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="dates"),
        CheckConstraint("manager_employee_id <> delegate_employee_id", name="not_self"),
    )
