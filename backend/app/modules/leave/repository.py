import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.leave.models import LeaveBalanceEntry, LeaveRequest, LeaveType

HOLDING_STATUSES = ("SUBMITTED", "APPROVED")  # requests that hold days (BR-LEAVE-03/05)


def lock_employee(session: Session, employee_id: uuid.UUID) -> None:
    """Serializes balance checks for one employee until the transaction ends, so two
    submissions at once can't both spend the same days."""
    session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(str(employee_id), 0))))


def list_types(
    session: Session, organization_id: uuid.UUID, include_archived: bool
) -> list[LeaveType]:
    query = select(LeaveType).where(LeaveType.organization_id == organization_id)
    if not include_archived:
        query = query.where(LeaveType.archived.is_(False))
    return list(session.scalars(query.order_by(LeaveType.name)))


def get_type(session: Session, organization_id: uuid.UUID, type_id: uuid.UUID) -> LeaveType | None:
    return session.scalar(
        select(LeaveType).where(
            LeaveType.organization_id == organization_id, LeaveType.id == type_id
        )
    )


def get_type_by_name(session: Session, organization_id: uuid.UUID, name: str) -> LeaveType | None:
    return session.scalar(
        select(LeaveType).where(
            LeaveType.organization_id == organization_id, LeaveType.name == name
        )
    )


def is_type_used(session: Session, organization_id: uuid.UUID, type_id: uuid.UUID) -> bool:
    """Whether the type has any request or balance entry."""
    return any(
        session.scalar(
            select(model.id)
            .where(model.organization_id == organization_id, model.leave_type_id == type_id)
            .limit(1)
        )
        for model in (LeaveRequest, LeaveBalanceEntry)
    )


def list_entries(
    session: Session,
    organization_id: uuid.UUID,
    employee_id: uuid.UUID,
    type_id: uuid.UUID,
    period: int,
) -> list[LeaveBalanceEntry]:
    return list(
        session.scalars(
            select(LeaveBalanceEntry)
            .where(
                LeaveBalanceEntry.organization_id == organization_id,
                LeaveBalanceEntry.employee_id == employee_id,
                LeaveBalanceEntry.leave_type_id == type_id,
                LeaveBalanceEntry.period == period,
            )
            .order_by(LeaveBalanceEntry.created_at, LeaveBalanceEntry.id)
        )
    )


def sum_request_days(
    session: Session,
    organization_id: uuid.UUID,
    employee_id: uuid.UUID,
    type_id: uuid.UUID,
    year: int,
    status: str,
) -> Decimal:
    # shortcut: a request counts in the year it starts; split across years if HR asks for it
    total = session.scalar(
        select(func.coalesce(func.sum(LeaveRequest.working_days), 0)).where(
            LeaveRequest.organization_id == organization_id,
            LeaveRequest.employee_id == employee_id,
            LeaveRequest.leave_type_id == type_id,
            LeaveRequest.status == status,
            LeaveRequest.start_date.between(date(year, 1, 1), date(year, 12, 31)),
        )
    )
    return Decimal(total)


def get_request(
    session: Session, organization_id: uuid.UUID, request_id: uuid.UUID, *, for_update=False
) -> LeaveRequest | None:
    query = select(LeaveRequest).where(
        LeaveRequest.organization_id == organization_id, LeaveRequest.id == request_id
    )
    return session.scalar(query.with_for_update() if for_update else query)


def list_requests(
    session: Session,
    organization_id: uuid.UUID,
    *,
    employee_ids: list[uuid.UUID] | None = None,
    statuses: tuple[str, ...] | None = None,
    year: int | None = None,
    approver_id: uuid.UUID | None = None,
    overlapping: tuple[date, date] | None = None,
) -> list[LeaveRequest]:
    query = select(LeaveRequest).where(LeaveRequest.organization_id == organization_id)
    if employee_ids is not None:
        query = query.where(LeaveRequest.employee_id.in_(employee_ids))
    if statuses:
        query = query.where(LeaveRequest.status.in_(statuses))
    if year is not None:
        query = query.where(LeaveRequest.start_date.between(date(year, 1, 1), date(year, 12, 31)))
    if approver_id is not None:
        query = query.where(LeaveRequest.approver_employee_id == approver_id)
    if overlapping is not None:
        start, end = overlapping
        query = query.where(LeaveRequest.start_date <= end, LeaveRequest.end_date >= start)
    return list(session.scalars(query.order_by(LeaveRequest.start_date.desc(), LeaveRequest.id)))
