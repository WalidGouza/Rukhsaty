import uuid
from datetime import date as Date

from pydantic import BaseModel


class DelegationIn(BaseModel):
    manager_id: uuid.UUID | None = None  # None: the caller's own approvals
    delegate_id: uuid.UUID
    start_date: Date
    end_date: Date


class Delegation(BaseModel):
    id: uuid.UUID
    manager: str
    delegate: str
    start_date: Date
    end_date: Date


class Colleague(BaseModel):
    """Someone who can be chosen as a delegate."""

    id: uuid.UUID
    name: str
    manages: bool  # has a team: HR may delegate their approvals
