import uuid
from datetime import datetime

from sqlalchemy import DateTime, Engine, ForeignKey, MetaData, create_engine, func
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column

# Stable constraint names so Alembic can drop them on downgrade
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def make_engine(database_url: str) -> Engine:
    # Short connect timeout so /health answers fast when the database is down
    return create_engine(database_url, pool_pre_ping=True, connect_args={"connect_timeout": 2})


class Base(DeclarativeBase):
    """Every table: UUIDv7 primary key, created_at and updated_at stored in UTC."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class OrganizationScoped:
    """Mixin for business tables: every row belongs to exactly one organization (BR-GEN-01)."""

    @declared_attr
    def organization_id(cls) -> Mapped[uuid.UUID]:
        return mapped_column(ForeignKey("organization.id", ondelete="RESTRICT"), index=True)
