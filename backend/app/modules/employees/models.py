import uuid
from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, OrganizationScoped

EMPLOYEE_STATUSES = ("active", "deactivated")
ROLES = ("employee", "manager", "hr", "finance", "admin")


class Department(OrganizationScoped, Base):
    __tablename__ = "department"

    name: Mapped[str] = mapped_column(String(120))
    # Never deleted (BR-GEN-05 spirit): archived departments leave pickers but stay on history
    archived: Mapped[bool] = mapped_column(default=False, server_default=false())
    # More people absent on one day: approvers are warned (BR-LEAVE-12). None: never.
    max_absent: Mapped[int | None] = mapped_column(SmallInteger)

    __table_args__ = (UniqueConstraint("organization_id", "name"),)


class Employee(OrganizationScoped, Base):
    """An HR record. Can exist without a user; a user has at most one employee."""

    __tablename__ = "employee"

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("user.id", ondelete="RESTRICT"), unique=True
    )
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    job_title: Mapped[str | None] = mapped_column(String(120))
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("department.id", ondelete="RESTRICT"), index=True
    )
    manager_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("employee.id", ondelete="RESTRICT"), index=True
    )
    hire_date: Mapped[date]
    status: Mapped[str] = mapped_column(String(20))

    __table_args__ = (CheckConstraint(f"status IN {EMPLOYEE_STATUSES}", name="status"),)


class RoleAssignment(OrganizationScoped, Base):
    __tablename__ = "role_assignment"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user.id", ondelete="RESTRICT"))
    role: Mapped[str] = mapped_column(String(20))

    __table_args__ = (
        UniqueConstraint("user_id", "role"),
        CheckConstraint(f"role IN {ROLES}", name="role"),
    )
