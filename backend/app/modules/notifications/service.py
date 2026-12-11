"""Notifications: what a user should know (RUK-43). Other modules call notify(); everyone reads
only their own."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.modules.auth.service import CurrentUser
from app.modules.notifications import repository
from app.modules.notifications.models import Notification
from app.modules.notifications.schemas import NotificationItem, Notifications

LATEST = 50


class NotificationNotFound(DomainError):
    status_code = 404
    code = "notification_not_found"


def notify(
    session: Session,
    organization_id: uuid.UUID,
    user_ids: set[uuid.UUID],
    kind: str,
    entity_id: uuid.UUID,
    data: dict,
) -> None:
    """Part of the caller's transaction: sent only if the change it tells about is saved.
    Callers put in data only what these users may see."""
    session.add_all(
        Notification(
            organization_id=organization_id,
            user_id=user_id,
            kind=kind,
            entity_id=entity_id,
            data=data,
        )
        for user_id in user_ids
    )


def settle(session: Session, organization_id: uuid.UUID, entity_id: uuid.UUID, kind: str) -> None:
    """Nothing left to do: those notifications become read, for everyone who got one.
    Part of the caller's transaction."""
    session.flush()
    repository.mark_entity_read(session, organization_id, entity_id, kind)


def list_mine(session: Session, current_user: CurrentUser) -> Notifications:
    org_id, user_id = current_user.organization_id, current_user.user_id
    return Notifications(
        unread=repository.count_unread(session, org_id, user_id),
        items=[
            NotificationItem(
                id=n.id,
                kind=n.kind,
                entity_id=n.entity_id,
                read=n.read_at is not None,
                created_at=n.created_at,
                **n.data,
            )
            for n in repository.list_latest(session, org_id, user_id, LATEST)
        ],
    )


def mark_read(session: Session, current_user: CurrentUser, notification_id: uuid.UUID) -> None:
    notification = repository.get_notification(
        session, current_user.organization_id, current_user.user_id, notification_id
    )
    if notification is None:
        raise NotificationNotFound
    if notification.read_at is None:
        notification.read_at = datetime.now(UTC)
        session.commit()


def mark_all_read(session: Session, current_user: CurrentUser) -> None:
    repository.mark_all_read(session, current_user.organization_id, current_user.user_id)
    session.commit()
