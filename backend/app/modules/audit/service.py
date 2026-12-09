"""The one way every module writes the audit log (BR-GEN-02, RUK-45)."""

import json
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog


def _jsonable(value: dict[str, Any] | None) -> dict[str, Any] | None:
    # Dates, decimals and UUIDs become strings, so JSONB stores exactly what was shown
    return None if value is None else json.loads(json.dumps(value, default=str))


def record(
    session: Session,
    *,
    organization_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    old: dict[str, Any] | None = None,
    new: dict[str, Any] | None = None,
) -> None:
    """Adds an entry to the caller's transaction: it is committed, or rolled back, with the
    change it describes."""
    session.add(
        AuditLog(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            old_value=_jsonable(old),
            new_value=_jsonable(new),
        )
    )


def history(
    session: Session, organization_id: uuid.UUID, entity_type: str, entity_id: uuid.UUID
) -> list[AuditLog]:
    return list(
        session.scalars(
            select(AuditLog)
            .where(
                AuditLog.organization_id == organization_id,
                AuditLog.entity_type == entity_type,
                AuditLog.entity_id == entity_id,
            )
            .order_by(AuditLog.created_at, AuditLog.id)
        )
    )
