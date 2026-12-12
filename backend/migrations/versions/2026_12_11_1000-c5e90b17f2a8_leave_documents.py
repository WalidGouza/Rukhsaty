"""leave documents

Revision ID: c5e90b17f2a8
Revises: 8a41c7e5d093
Create Date: 2026-12-11 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c5e90b17f2a8"
down_revision: str | Sequence[str] | None = "8a41c7e5d093"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamp(name: str) -> sa.Column:
    return sa.Column(
        name, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("leave_type", sa.Column("document_above_days", sa.SmallInteger(), nullable=True))
    op.create_table(
        "leave_document",
        sa.Column("leave_request_id", sa.Uuid(), nullable=False),
        sa.Column("content_type", sa.String(length=40), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        sa.ForeignKeyConstraint(
            ["leave_request_id"],
            ["leave_request.id"],
            name=op.f("fk_leave_document_leave_request_id_leave_request"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_leave_document_organization_id_organization"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_leave_document")),
        sa.UniqueConstraint("leave_request_id", name=op.f("uq_leave_document_leave_request_id")),
    )
    op.create_index(
        op.f("ix_leave_document_organization_id"), "leave_document", ["organization_id"]
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("leave_document")
    op.drop_column("leave_type", "document_above_days")
