import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    exists,
    false,
    text,
)
from sqlalchemy.orm import Mapped, column_property, mapped_column

from app.core.database import Base, OrganizationScoped

# Statuses from docs/workflows.md
REQUEST_STATUSES = ("DRAFT", "SUBMITTED", "APPROVED", "REJECTED", "CANCELLED")
ENTRY_KINDS = ("opening", "accrual", "adjustment", "carry_over", "expiry", "seniority")

# Days are counted to the half day
Days = Numeric(5, 1)


class LeaveType(OrganizationScoped, Base):
    __tablename__ = "leave_type"

    name: Mapped[str] = mapped_column(String(80))
    uses_balance: Mapped[bool]
    accrual_days_per_month: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    carry_over_limit: Mapped[Decimal | None] = mapped_column(Days)
    half_days_allowed: Mapped[bool] = mapped_column(default=True)
    requires_document: Mapped[bool] = mapped_column(default=False)
    # Only above this many working days (BR-LEAVE-09). None: always
    document_above_days: Mapped[int | None] = mapped_column(SmallInteger)
    fixed_days_per_event: Mapped[Decimal | None] = mapped_column(Days)
    backdating_limit_days: Mapped[int] = mapped_column(SmallInteger, default=0)
    archived: Mapped[bool] = mapped_column(default=False)
    # A default type whose placeholder values HR has not confirmed yet
    to_verify: Mapped[bool] = mapped_column(default=False, server_default=false())

    # Legal annual leave, whatever its name: the type that gets seniority days (BR-LEAVE-06)
    is_annual: Mapped[bool] = mapped_column(default=False, server_default=false())

    __table_args__ = (
        UniqueConstraint("organization_id", "name"),
        Index(
            "uq_leave_type_annual",
            "organization_id",
            unique=True,
            postgresql_where=text("is_annual AND NOT archived"),
        ),
    )


class LeaveBalanceEntry(OrganizationScoped, Base):
    """The balance ledger: balances are sums of entries, never a stored number (BR-LEAVE-05)."""

    __tablename__ = "leave_balance_entry"

    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employee.id", ondelete="RESTRICT"), index=True
    )
    leave_type_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leave_type.id", ondelete="RESTRICT")
    )
    period: Mapped[int] = mapped_column(SmallInteger)  # calendar year (open question Q2)
    kind: Mapped[str] = mapped_column(String(20))
    days: Mapped[Decimal] = mapped_column(Days)
    reason: Mapped[str | None] = mapped_column(Text)
    # First day of the month an accrual or seniority entry is for
    accrual_month: Mapped[date | None]
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("user.id", ondelete="RESTRICT")
    )

    __table_args__ = (
        CheckConstraint(f"kind IN {ENTRY_KINDS}", name="kind"),
        # One entry per month: running the accrual again adds nothing
        UniqueConstraint(
            "employee_id",
            "leave_type_id",
            "kind",
            "accrual_month",
            name="uq_leave_balance_entry_month",
        ),
    )


class LeaveRequest(OrganizationScoped, Base):
    __tablename__ = "leave_request"

    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employee.id", ondelete="RESTRICT"), index=True
    )
    leave_type_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leave_type.id", ondelete="RESTRICT")
    )
    start_date: Mapped[date]
    end_date: Mapped[date]
    start_half: Mapped[bool] = mapped_column(default=False)  # starts in the afternoon
    end_half: Mapped[bool] = mapped_column(default=False)  # ends at noon
    working_days: Mapped[Decimal] = mapped_column(Days)
    status: Mapped[str] = mapped_column(String(12), index=True)
    reason: Mapped[str | None] = mapped_column(Text)
    # Who decides, fixed at submission (BR-GEN-07). None: HR decides.
    approver_employee_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("employee.id", ondelete="RESTRICT"), index=True
    )
    decided_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("user.id", ondelete="RESTRICT")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_comment: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint(f"status IN {REQUEST_STATUSES}", name="status"),
        CheckConstraint("end_date >= start_date", name="dates"),
    )


class LeaveDocument(OrganizationScoped, Base):
    """A supporting document, such as a medical certificate (RUK-52, decision 0006)."""

    __tablename__ = "leave_document"

    leave_request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leave_request.id", ondelete="RESTRICT"), unique=True
    )
    content_type: Mapped[str] = mapped_column(String(40))
    content: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)


LeaveRequest.has_document = column_property(
    exists()
    .where(LeaveDocument.leave_request_id == LeaveRequest.id)
    .correlate_except(LeaveDocument)
)
