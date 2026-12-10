"""leave type to verify

Revision ID: 5d2b7a91c3ee
Revises: 0e39efe1e04e
Create Date: 2026-12-10 14:10:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5d2b7a91c3ee"
down_revision: str | Sequence[str] | None = "0e39efe1e04e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "leave_type",
        sa.Column("to_verify", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    # The default types saved before this still hold placeholder values
    op.execute(
        "UPDATE leave_type SET to_verify = true WHERE name IN"
        " ('Congé annuel', 'Congé maladie', 'Congé sans solde', 'Congé exceptionnel')"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("leave_type", "to_verify")
