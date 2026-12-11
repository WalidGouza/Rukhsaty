import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.modules.notifications.models import Notification


def _mine(organization_id: uuid.UUID, user_id: uuid.UUID):
    return Notification.organization_id == organization_id, Notification.user_id == user_id


def list_latest(
    session: Session, organization_id: uuid.UUID, user_id: uuid.UUID, limit: int
) -> list[Notification]:
    return list(
        session.scalars(
            select(Notification)
            .where(*_mine(organization_id, user_id))
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(limit)
        )
    )


def count_unread(session: Session, organization_id: uuid.UUID, user_id: uuid.UUID) -> int:
    query = select(func.count()).where(
        *_mine(organization_id, user_id), Notification.read_at.is_(None)
    )
    return session.scalar(query) or 0


def get_notification(
    session: Session, organization_id: uuid.UUID, user_id: uuid.UUID, notification_id: uuid.UUID
) -> Notification | None:
    return session.scalar(
        select(Notification).where(
            *_mine(organization_id, user_id), Notification.id == notification_id
        )
    )


def mark_all_read(session: Session, organization_id: uuid.UUID, user_id: uuid.UUID) -> None:
    session.execute(
        update(Notification)
        .where(*_mine(organization_id, user_id), Notification.read_at.is_(None))
        .values(read_at=func.now())
    )


def mark_entity_read(
    session: Session, organization_id: uuid.UUID, entity_id: uuid.UUID, kind: str
) -> None:
    session.execute(
        update(Notification)
        .where(
            Notification.organization_id == organization_id,
            Notification.entity_id == entity_id,
            Notification.kind == kind,
            Notification.read_at.is_(None),
        )
        .values(read_at=func.now())
    )
