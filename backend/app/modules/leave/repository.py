import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import Integer, cast, delete, extract, func, select
from sqlalchemy.orm import Session

from app.modules.leave.models import LeaveBalanceEntry, LeaveDocument, LeaveRequest, LeaveType

HOLDING_STATUSES = ("SUBMITTED", "APPROVED")  # requests that hold days (BR-LEAVE-03/05)


def lock(session: Session, key: uuid.UUID) -> None:
    """Serializes work on one employee's balance, or one organization's accrual, until the
    transaction ends, so two submissions at once can't both spend the same days."""
    session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(str(key), 0))))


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


def get_annual_type(session: Session, organization_id: uuid.UUID) -> LeaveType | None:
    return session.scalar(
        select(LeaveType).where(
            LeaveType.organization_id == organization_id,
            LeaveType.is_annual,
            LeaveType.archived.is_(False),
        )
    )


def list_entries(
    session: Session,
    organization_id: uuid.UUID,
    *,
    employee_id: uuid.UUID | None = None,
    type_id: uuid.UUID | None = None,
    accrual_month: date | None = None,
) -> list[LeaveBalanceEntry]:
    query = select(LeaveBalanceEntry).where(LeaveBalanceEntry.organization_id == organization_id)
    if employee_id is not None:
        query = query.where(LeaveBalanceEntry.employee_id == employee_id)
    if type_id is not None:
        query = query.where(LeaveBalanceEntry.leave_type_id == type_id)
    if accrual_month is not None:
        query = query.where(LeaveBalanceEntry.accrual_month == accrual_month)
    return list(session.scalars(query.order_by(LeaveBalanceEntry.created_at, LeaveBalanceEntry.id)))


@dataclass(frozen=True)
class HeldDays:
    employee_id: uuid.UUID
    leave_type_id: uuid.UUID
    year: int
    status: str
    days: Decimal


def list_held_days(
    session: Session,
    organization_id: uuid.UUID,
    *,
    employee_id: uuid.UUID | None = None,
    type_id: uuid.UUID | None = None,
) -> list[HeldDays]:
    """Days held by submitted and approved requests, by employee, type, year and status."""
    # shortcut: a request counts in the year it starts; split across years if HR asks for it
    year = cast(extract("year", LeaveRequest.start_date), Integer)
    keys = (LeaveRequest.employee_id, LeaveRequest.leave_type_id, year, LeaveRequest.status)
    query = (
        select(*keys, func.sum(LeaveRequest.working_days))
        .where(
            LeaveRequest.organization_id == organization_id,
            LeaveRequest.status.in_(HOLDING_STATUSES),
        )
        .group_by(*keys)
    )
    if employee_id is not None:
        query = query.where(LeaveRequest.employee_id == employee_id)
    if type_id is not None:
        query = query.where(LeaveRequest.leave_type_id == type_id)
    return [HeldDays(*row) for row in session.execute(query)]


def get_request(
    session: Session, organization_id: uuid.UUID, request_id: uuid.UUID, *, for_update=False
) -> LeaveRequest | None:
    query = select(LeaveRequest).where(
        LeaveRequest.organization_id == organization_id, LeaveRequest.id == request_id
    )
    return session.scalar(query.with_for_update() if for_update else query)


def get_document(
    session: Session, organization_id: uuid.UUID, request_id: uuid.UUID
) -> LeaveDocument | None:
    return session.scalar(
        select(LeaveDocument).where(
            LeaveDocument.organization_id == organization_id,
            LeaveDocument.leave_request_id == request_id,
        )
    )


def list_documents_ended_by(
    session: Session, organization_id: uuid.UUID, day: date
) -> list[LeaveDocument]:
    """Documents of requests whose last day is that one, or earlier."""
    return list(
        session.scalars(
            select(LeaveDocument)
            .join(LeaveRequest, LeaveRequest.id == LeaveDocument.leave_request_id)
            .where(LeaveDocument.organization_id == organization_id, LeaveRequest.end_date <= day)
        )
    )


def delete_document(session: Session, document: LeaveDocument) -> None:
    session.execute(
        delete(LeaveDocument).where(
            LeaveDocument.organization_id == document.organization_id,
            LeaveDocument.id == document.id,
        )
    )


def list_requests(
    session: Session,
    organization_id: uuid.UUID,
    *,
    employee_ids: list[uuid.UUID] | None = None,
    statuses: tuple[str, ...] | None = None,
    year: int | None = None,
    approver_id: uuid.UUID | None = None,
    type_ids: list[uuid.UUID] | None = None,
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
    if type_ids is not None:
        query = query.where(LeaveRequest.leave_type_id.in_(type_ids))
    if overlapping is not None:
        start, end = overlapping
        query = query.where(LeaveRequest.start_date <= end, LeaveRequest.end_date >= start)
    return list(session.scalars(query.order_by(LeaveRequest.start_date.desc(), LeaveRequest.id)))
