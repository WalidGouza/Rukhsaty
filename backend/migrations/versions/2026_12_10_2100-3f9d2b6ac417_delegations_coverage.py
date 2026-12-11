"""delegations, department coverage threshold

Revision ID: 3f9d2b6ac417
Revises: 7c1e4f08b2d6
Create Date: 2026-12-10 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3f9d2b6ac417"
down_revision: str | Sequence[str] | None = "7c1e4f08b2d6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamp(name: str) -> sa.Column:
    return sa.Column(
        name, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("department", sa.Column("max_absent", sa.SmallInteger(), nullable=True))
    op.create_table(
        "delegation",
        sa.Column("manager_employee_id", sa.Uuid(), nullable=False),
        sa.Column("delegate_employee_id", sa.Uuid(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("cancelled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        sa.CheckConstraint("end_date >= start_date", name=op.f("ck_delegation_dates")),
        sa.CheckConstraint(
            "manager_employee_id <> delegate_employee_id", name=op.f("ck_delegation_not_self")
        ),
        sa.ForeignKeyConstraint(
            ["manager_employee_id"],
            ["employee.id"],
            name=op.f("fk_delegation_manager_employee_id_employee"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["delegate_employee_id"],
            ["employee.id"],
            name=op.f("fk_delegation_delegate_employee_id_employee"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_delegation_organization_id_organization"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_delegation")),
    )
    for column in ("manager_employee_id", "organization_id"):
        op.create_index(op.f(f"ix_delegation_{column}"), "delegation", [column])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("delegation")
    op.drop_column("department", "max_absent")
