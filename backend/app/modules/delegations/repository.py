import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.delegations.models import Delegation
from app.modules.employees.models import Employee


def lock_manager(session: Session, organization_id: uuid.UUID, employee_id: uuid.UUID) -> None:
    """Two delegations of one manager are created one after the other, never at once."""
    session.execute(
        select(Employee.id)
        .where(Employee.organization_id == organization_id, Employee.id == employee_id)
        .with_for_update()
    )


def get_delegation(
    session: Session, organization_id: uuid.UUID, delegation_id: uuid.UUID
) -> Delegation | None:
    return session.scalar(
        select(Delegation)
        .where(Delegation.organization_id == organization_id, Delegation.id == delegation_id)
        .with_for_update()
    )


def list_delegations(
    session: Session,
    organization_id: uuid.UUID,
    start: date,
    end: date | None = None,
    *,
    manager_id: uuid.UUID | None = None,
) -> list[Delegation]:
    """Those not cancelled that have at least one day from start to end (no end: any later day)."""
    query = select(Delegation).where(
        Delegation.organization_id == organization_id,
        Delegation.cancelled.is_(False),
        Delegation.end_date >= start,
    )
    if end is not None:
        query = query.where(Delegation.start_date <= end)
    if manager_id is not None:
        query = query.where(Delegation.manager_employee_id == manager_id)
    return list(session.scalars(query.order_by(Delegation.start_date, Delegation.id)))
