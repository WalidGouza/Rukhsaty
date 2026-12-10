"""leave balances: annual leave flag, accrual month

Revision ID: 7c1e4f08b2d6
Revises: 5d2b7a91c3ee
Create Date: 2026-12-10 18:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7c1e4f08b2d6"
down_revision: str | Sequence[str] | None = "5d2b7a91c3ee"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KINDS = "'opening', 'accrual', 'adjustment', 'carry_over', 'expiry'"
CHECK = "ck_leave_balance_entry_kind"
UNIQUE = "uq_leave_balance_entry_month"


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "leave_type",
        sa.Column("is_annual", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.execute(
        "UPDATE leave_type SET is_annual = true"
        " WHERE name = 'Congé annuel' AND uses_balance AND NOT archived"
    )
    op.create_index(
        "uq_leave_type_annual",
        "leave_type",
        ["organization_id"],
        unique=True,
        postgresql_where=sa.text("is_annual AND NOT archived"),
    )
    op.add_column("leave_balance_entry", sa.Column("accrual_month", sa.Date(), nullable=True))
    op.create_unique_constraint(
        op.f(UNIQUE),
        "leave_balance_entry",
        ["employee_id", "leave_type_id", "kind", "accrual_month"],
    )
    op.drop_constraint(op.f(CHECK), "leave_balance_entry", type_="check")
    op.create_check_constraint(
        op.f(CHECK), "leave_balance_entry", f"kind IN ({KINDS}, 'seniority')"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f(UNIQUE), "leave_balance_entry", type_="unique")
    op.execute("UPDATE leave_balance_entry SET kind = 'accrual' WHERE kind = 'seniority'")
    op.drop_constraint(op.f(CHECK), "leave_balance_entry", type_="check")
    op.create_check_constraint(op.f(CHECK), "leave_balance_entry", f"kind IN ({KINDS})")
    op.drop_column("leave_balance_entry", "accrual_month")
    op.drop_index("uq_leave_type_annual", table_name="leave_type")
    op.drop_column("leave_type", "is_annual")
