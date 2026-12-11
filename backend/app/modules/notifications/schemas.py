import uuid
from datetime import date as Date
from datetime import datetime

from pydantic import BaseModel


class NotificationItem(BaseModel):
    id: uuid.UUID
    kind: str
    entity_id: uuid.UUID
    read: bool
    created_at: datetime
    employee: str
    leave_type: str
    start_date: Date
    end_date: Date
    start_half: bool
    end_half: bool


class Notifications(BaseModel):
    unread: int
    items: list[NotificationItem]  # the latest
