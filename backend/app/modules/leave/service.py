"""Leave: types, balances and the leave request workflow. The reference module for v1.

Every public function takes the caller, checks permissions, applies the business rules (BR-xx),
writes the audit entry and commits, in that order and in one transaction."""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.errors import DomainError, Forbidden
from app.modules.audit import service as audit
from app.modules.auth.service import CurrentUser
from app.modules.employees import service as employees
from app.modules.employees.models import Employee
from app.modules.employees.service import Actor
from app.modules.leave import repository
from app.modules.leave.default_types import DEFAULT_TYPES
from app.modules.leave.models import LeaveBalanceEntry, LeaveRequest, LeaveType
from app.modules.leave.repository import HOLDING_STATUSES
from app.modules.leave.schemas import (
    ApprovedItem,
    Balance,
    BalanceEntry,
    HistoryEntry,
    InboxItem,
    LeaveTypeIn,
    OpeningBalanceIn,
    Request,
    RequestIn,
)
from app.modules.organizations import service as organizations

# docs/workflows.md: action → (allowed current statuses, new status). Anything else is refused.
TRANSITIONS: dict[str, tuple[frozenset[str], str]] = {
    "submit": (frozenset({"DRAFT"}), "SUBMITTED"),
    "approve": (frozenset({"SUBMITTED"}), "APPROVED"),
    "reject": (frozenset({"SUBMITTED"}), "REJECTED"),
    "cancel": (frozenset({"SUBMITTED", "APPROVED"}), "CANCELLED"),
    "hr_cancel": (frozenset({"APPROVED"}), "CANCELLED"),
}
SETTINGS_ROLES = ("hr", "admin")
MAX_REQUEST_SPAN = timedelta(days=366)
HALF = Decimal("0.5")


class LeaveTypeNotFound(DomainError):
    status_code = 404
    code = "leave_type_not_found"


class LeaveTypeExists(DomainError):
    status_code = 409
    code = "leave_type_exists"


class LeaveTypeArchived(DomainError):
    status_code = 422
    code = "leave_type_archived"


class LeaveTypeInUse(DomainError):
    status_code = 409
    code = "leave_type_in_use"


class LeaveTypeHasNoBalance(DomainError):
    status_code = 422
    code = "leave_type_has_no_balance"


class EmployeeNotFound(DomainError):
    status_code = 404
    code = "employee_not_found"


class RequestNotFound(DomainError):
    status_code = 404
    code = "leave_request_not_found"


class InvalidDates(DomainError):
    status_code = 422
    code = "invalid_dates"


class NoWorkingDays(DomainError):
    status_code = 422
    code = "no_working_days"


class HalfDayNotAllowed(DomainError):
    status_code = 422
    code = "half_day_not_allowed"


class ExceedsFixedDays(DomainError):
    status_code = 422
    code = "exceeds_fixed_days"


class StartInPast(DomainError):
    status_code = 422
    code = "start_in_past"


class Overlap(DomainError):
    status_code = 409
    code = "overlap"


class InsufficientBalance(DomainError):
    status_code = 422
    code = "insufficient_balance"


class InvalidTransition(DomainError):
    status_code = 409
    code = "invalid_transition"


class NotADraft(DomainError):
    status_code = 409
    code = "not_a_draft"


class SelfApproval(DomainError):
    status_code = 403
    code = "self_approval"


class CommentRequired(DomainError):
    status_code = 422
    code = "comment_required"


class AlreadyStarted(DomainError):
    status_code = 409
    code = "already_started"


# --- Working days (BR-LEAVE-01, -02) ------------------------------------------------------------


def count_working_days(
    start: date,
    end: date,
    *,
    start_half: bool,
    end_half: bool,
    rest_days: frozenset[int],
    holidays: set[date],
) -> Decimal:
    """Working days between start and end, both included. Weekly rest days (ISO weekdays) and
    public holidays don't count. start_half: starts in the afternoon. end_half: ends at noon."""
    if end < start or end - start > MAX_REQUEST_SPAN or (start == end and start_half and end_half):
        raise InvalidDates
    total = Decimal(0)
    day = start
    while day <= end:
        if day.isoweekday() not in rest_days and day not in holidays:
            total += 1
            if day == start and start_half:
                total -= HALF
            if day == end and end_half:
                total -= HALF
        day += timedelta(days=1)
    return total


def _working_days(session: Session, org_id: uuid.UUID, leave_type: LeaveType, body) -> Decimal:
    """BR-LEAVE-01, -02 and -10 for a request's dates, with the organization's current settings."""
    if (body.start_half or body.end_half) and not leave_type.half_days_allowed:
        raise HalfDayNotAllowed
    # Before reading the holidays: each year asked for is filled in
    if not 2000 <= body.start_date.year <= body.end_date.year <= 2100:
        raise InvalidDates
    if not timedelta(0) <= body.end_date - body.start_date <= MAX_REQUEST_SPAN:
        raise InvalidDates
    days = count_working_days(
        body.start_date,
        body.end_date,
        start_half=body.start_half,
        end_half=body.end_half,
        rest_days=organizations.rest_days(session, org_id),
        holidays=organizations.holiday_dates(session, org_id, body.start_date, body.end_date),
    )
    if days <= 0:
        raise NoWorkingDays
    if leave_type.fixed_days_per_event is not None and days > leave_type.fixed_days_per_event:
        raise ExceedsFixedDays
    return days


# --- Leave types (RUK-29) -----------------------------------------------------------------------


def list_types(session: Session, current_user: CurrentUser, include_archived=False):
    return repository.list_types(session, current_user.organization_id, include_archived)


def _type_snapshot(leave_type: LeaveType) -> dict:
    fields = (*LeaveTypeIn.model_fields, "to_verify")
    return {field: getattr(leave_type, field) for field in fields}


def _get_type(session: Session, org_id: uuid.UUID, type_id: uuid.UUID) -> LeaveType:
    leave_type = repository.get_type(session, org_id, type_id)
    if leave_type is None:
        raise LeaveTypeNotFound
    return leave_type


def _check_name_free(session, org_id, name, type_id=None) -> None:
    existing = repository.get_type_by_name(session, org_id, name)
    if existing and existing.id != type_id:
        raise LeaveTypeExists


def add_default_types(session: Session, org_id: uuid.UUID) -> dict[str, LeaveType]:
    """The types a new organization starts with, by name. Part of the caller's transaction."""
    types = {
        fields["name"]: LeaveType(organization_id=org_id, to_verify=True, **fields)
        for fields in DEFAULT_TYPES
    }
    session.add_all(types.values())
    session.flush()
    return types


def create_type(session: Session, current_user: CurrentUser, body: LeaveTypeIn) -> LeaveType:
    employees.get_actor(session, current_user).require_any(*SETTINGS_ROLES)
    org_id = current_user.organization_id
    _check_name_free(session, org_id, body.name)
    leave_type = LeaveType(organization_id=org_id, **body.model_dump())
    session.add(leave_type)
    session.flush()
    _audit(session, current_user, "leave_type.created", leave_type, new=_type_snapshot(leave_type))
    session.commit()
    return leave_type


def update_type(
    session: Session, current_user: CurrentUser, type_id: uuid.UUID, body: LeaveTypeIn
) -> LeaveType:
    employees.get_actor(session, current_user).require_any(*SETTINGS_ROLES)
    org_id = current_user.organization_id
    leave_type = _usable_type(session, org_id, type_id)
    _check_name_free(session, org_id, body.name, leave_type.id)
    # Switching it would hide people's balances, or limit requests already made
    if body.uses_balance != leave_type.uses_balance and repository.is_type_used(
        session, org_id, type_id
    ):
        raise LeaveTypeInUse
    old = _type_snapshot(leave_type)
    for field, value in body.model_dump().items():
        setattr(leave_type, field, value)
    leave_type.to_verify = False
    _audit(
        session,
        current_user,
        "leave_type.changed",
        leave_type,
        old=old,
        new=_type_snapshot(leave_type),
    )
    session.commit()
    return leave_type


def archive_type(session: Session, current_user: CurrentUser, type_id: uuid.UUID) -> LeaveType:
    """Types are never deleted (BR-GEN-04): archiving hides them from new requests."""
    employees.get_actor(session, current_user).require_any(*SETTINGS_ROLES)
    leave_type = _get_type(session, current_user.organization_id, type_id)
    if not leave_type.archived:
        leave_type.archived = True
        _audit(
            session,
            current_user,
            "leave_type.archived",
            leave_type,
            old={"archived": False},
            new={"archived": True},
        )
        session.commit()
    return leave_type


# --- Balances (RUK-30, RUK-31; BR-LEAVE-05) -----------------------------------------------------


def _balance(
    session: Session, org_id: uuid.UUID, employee_id: uuid.UUID, leave_type: LeaveType, year: int
) -> Balance:
    entries = repository.list_entries(session, org_id, employee_id, leave_type.id, year)

    def total(*kinds: str) -> Decimal:
        return sum((e.days for e in entries if e.kind in kinds), Decimal(0))

    opening = total("opening")
    accrued = total("accrual")
    adjustments = total("adjustment", "carry_over", "expiry")
    approved = repository.sum_request_days(
        session, org_id, employee_id, leave_type.id, year, "APPROVED"
    )
    pending = repository.sum_request_days(
        session, org_id, employee_id, leave_type.id, year, "SUBMITTED"
    )
    available = opening + accrued + adjustments - approved - pending
    return Balance(
        leave_type_id=leave_type.id,
        leave_type=leave_type.name,
        uses_balance=leave_type.uses_balance,
        opening=opening,
        accrued=accrued,
        adjustments=adjustments,
        approved=approved,
        pending=pending,
        available=available if leave_type.uses_balance else None,
        entries=[BalanceEntry.model_validate(e) for e in entries],
    )


def _can_see_employee(actor: Actor, employee: Employee) -> bool:
    """Own data; managers for their direct reports; HR for everyone (roles-and-permissions.md)."""
    return (
        employee.id == actor.employee.id
        or actor.has_any("hr")
        or (actor.has_any("manager") and employee.manager_id == actor.employee.id)
    )


def balances(
    session: Session,
    current_user: CurrentUser,
    year: int | None = None,
    employee_id: uuid.UUID | None = None,
) -> list[Balance]:
    actor = employees.get_actor(session, current_user)
    org_id = current_user.organization_id
    employee = actor.employee
    if employee_id is not None and employee_id != employee.id:
        found = employees.get_employee(session, org_id, employee_id)
        if found is None:
            raise EmployeeNotFound
        if not _can_see_employee(actor, found):
            raise Forbidden
        employee = found
    year = year or organizations.today(session, org_id).year
    return [
        _balance(session, org_id, employee.id, leave_type, year)
        for leave_type in repository.list_types(session, org_id, include_archived=False)
    ]


def set_opening_balance(
    session: Session, current_user: CurrentUser, body: OpeningBalanceIn
) -> Balance:
    """Setting it again adds a correcting entry; ledger entries are never overwritten."""
    employees.get_actor(session, current_user).require_any("hr")
    org_id = current_user.organization_id
    if employees.get_employee(session, org_id, body.employee_id) is None:
        raise EmployeeNotFound
    leave_type = _get_type(session, org_id, body.leave_type_id)
    if not leave_type.uses_balance:
        raise LeaveTypeHasNoBalance
    entries = repository.list_entries(session, org_id, body.employee_id, leave_type.id, body.period)
    current = sum((e.days for e in entries if e.kind == "opening"), Decimal(0))
    if body.days != current:
        entry = LeaveBalanceEntry(
            organization_id=org_id,
            employee_id=body.employee_id,
            leave_type_id=leave_type.id,
            period=body.period,
            kind="opening",
            days=body.days - current,
            reason=body.reason or ("Correction" if entries else None),
            created_by_user_id=current_user.user_id,
        )
        session.add(entry)
        session.flush()
        audit.record(
            session,
            organization_id=org_id,
            actor_user_id=current_user.user_id,
            action="balance.opening_set",
            entity_type="leave_balance_entry",
            entity_id=entry.id,
            old={"opening": current},
            new={
                "opening": body.days,
                "employee_id": body.employee_id,
                "leave_type_id": leave_type.id,
                "period": body.period,
            },
        )
        session.commit()
    return _balance(session, org_id, body.employee_id, leave_type, body.period)


# --- Requests (RUK-35, -36, -37, -38, -39) ------------------------------------------------------


def _to_schema(request: LeaveRequest, type_names: dict[uuid.UUID, str]) -> Request:
    return Request(
        id=request.id,
        leave_type_id=request.leave_type_id,
        leave_type=type_names.get(request.leave_type_id, ""),
        start_date=request.start_date,
        end_date=request.end_date,
        start_half=request.start_half,
        end_half=request.end_half,
        working_days=request.working_days,
        status=request.status,
        reason=request.reason,
        decision_comment=request.decision_comment,
        decided_at=request.decided_at,
        created_at=request.created_at,
    )


def _type_names(session: Session, org_id: uuid.UUID) -> dict[uuid.UUID, str]:
    return {t.id: t.name for t in repository.list_types(session, org_id, include_archived=True)}


def _schema(session: Session, request: LeaveRequest) -> Request:
    return _to_schema(request, _type_names(session, request.organization_id))


def _audit(session, current_user, action, entity, *, old=None, new=None) -> None:
    audit.record(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action=action,
        entity_type=entity.__tablename__,
        entity_id=entity.id,
        old=old,
        new=new,
    )


def _transition(
    session: Session,
    current_user: CurrentUser,
    request: LeaveRequest,
    action: str,
    comment: str | None = None,
) -> None:
    allowed, new_status = TRANSITIONS[action]
    if request.status not in allowed:
        raise InvalidTransition
    old_status, request.status = request.status, new_status
    _audit(
        session,
        current_user,
        f"leave_request.{action}",
        request,
        old={"status": old_status},
        new={"status": new_status, "working_days": request.working_days, "comment": comment},
    )


def _own_request(
    session: Session, actor: Actor, request_id: uuid.UUID, *, for_update=False
) -> LeaveRequest:
    request = repository.get_request(
        session, actor.organization_id, request_id, for_update=for_update
    )
    if request is None or request.employee_id != actor.employee.id:
        raise RequestNotFound
    return request


def _usable_type(session: Session, org_id: uuid.UUID, type_id: uuid.UUID) -> LeaveType:
    leave_type = _get_type(session, org_id, type_id)
    if leave_type.archived:
        raise LeaveTypeArchived
    return leave_type


def preview(session: Session, current_user: CurrentUser, body: RequestIn) -> Decimal:
    """The working days a request would take, shown before submitting (RUK-35 AC1)."""
    org_id = current_user.organization_id
    return _working_days(session, org_id, _usable_type(session, org_id, body.leave_type_id), body)


def create_draft(session: Session, current_user: CurrentUser, body: RequestIn) -> Request:
    actor = employees.get_actor(session, current_user)
    org_id = current_user.organization_id
    leave_type = _usable_type(session, org_id, body.leave_type_id)
    request = LeaveRequest(
        organization_id=org_id,
        employee_id=actor.employee.id,
        status="DRAFT",
        working_days=_working_days(session, org_id, leave_type, body),
        **body.model_dump(),
    )
    session.add(request)
    session.commit()
    return _schema(session, request)


def update_draft(
    session: Session, current_user: CurrentUser, request_id: uuid.UUID, body: RequestIn
) -> Request:
    actor = employees.get_actor(session, current_user)
    request = _own_request(session, actor, request_id, for_update=True)
    if request.status != "DRAFT":
        raise NotADraft
    leave_type = _usable_type(session, actor.organization_id, body.leave_type_id)
    request.working_days = _working_days(session, actor.organization_id, leave_type, body)
    for field, value in body.model_dump().items():
        setattr(request, field, value)
    session.commit()
    return _schema(session, request)


def delete_draft(session: Session, current_user: CurrentUser, request_id: uuid.UUID) -> None:
    """Drafts are the only requests ever deleted: they were never submitted (workflows.md)."""
    actor = employees.get_actor(session, current_user)
    request = _own_request(session, actor, request_id, for_update=True)
    if request.status != "DRAFT":
        raise NotADraft
    session.delete(request)
    session.commit()


def _check_not_in_past(session: Session, org_id: uuid.UUID, leave_type, start: date) -> None:
    """BR-LEAVE-08: no start in the past, except types with a backdating limit (sick leave)."""
    today = organizations.today(session, org_id)
    if start < today - timedelta(days=leave_type.backdating_limit_days):
        raise StartInPast


def _overlaps(a: LeaveRequest, b: LeaveRequest) -> bool:
    """Date ranges overlap, unless one ends at noon on the day the other starts after lunch."""
    if a.start_date > b.end_date or b.start_date > a.end_date:
        return False
    a_then_b = a.end_date == b.start_date and a.end_half and b.start_half
    b_then_a = b.end_date == a.start_date and b.end_half and a.start_half
    return not (a_then_b or b_then_a)


def submit(session: Session, current_user: CurrentUser, request_id: uuid.UUID) -> Request:
    actor = employees.get_actor(session, current_user)
    org_id = actor.organization_id
    repository.lock_employee(session, actor.employee.id)
    request = _own_request(session, actor, request_id, for_update=True)
    if request.status != "DRAFT":
        raise InvalidTransition
    leave_type = _usable_type(session, org_id, request.leave_type_id)
    # Recounted with today's settings: holiday or rest-day changes apply from now on (RUK-28)
    days = _working_days(session, org_id, leave_type, request)
    _check_not_in_past(session, org_id, leave_type, request.start_date)

    others = repository.list_requests(
        session,
        org_id,
        employee_ids=[actor.employee.id],
        statuses=HOLDING_STATUSES,
        overlapping=(request.start_date, request.end_date),
    )
    if any(_overlaps(request, other) for other in others if other.id != request.id):
        raise Overlap  # BR-LEAVE-03. shortcut: missions don't exist until v2

    if leave_type.uses_balance:  # BR-LEAVE-04, -05
        balance = _balance(session, org_id, actor.employee.id, leave_type, request.start_date.year)
        if days > Decimal(str(balance.available)):
            raise InsufficientBalance

    request.working_days = days
    approver = employees.find_approver(session, actor.employee)  # BR-GEN-07
    request.approver_employee_id = approver.id if approver else None
    _transition(session, current_user, request, "submit")
    session.commit()
    return _schema(session, request)


def cancel(session: Session, current_user: CurrentUser, request_id: uuid.UUID) -> Request:
    """BR-LEAVE-11: a submitted request any time, an approved one only before it starts."""
    actor = employees.get_actor(session, current_user)
    request = _own_request(session, actor, request_id, for_update=True)
    if request.status == "APPROVED" and request.start_date <= organizations.today(
        session, actor.organization_id
    ):
        raise AlreadyStarted
    _transition(session, current_user, request, "cancel")
    session.commit()
    return _schema(session, request)


def list_my_requests(
    session: Session, current_user: CurrentUser, status: str | None, year: int | None
) -> list[Request]:
    actor = employees.get_actor(session, current_user)
    requests = repository.list_requests(
        session,
        actor.organization_id,
        employee_ids=[actor.employee.id],
        statuses=(status,) if status else None,
        year=year,
    )
    names = _type_names(session, actor.organization_id)
    return [_to_schema(r, names) for r in requests]


def _can_decide(actor: Actor, request: LeaveRequest) -> bool:
    return request.approver_employee_id == actor.employee.id or actor.has_any("hr")


def request_history(
    session: Session, current_user: CurrentUser, request_id: uuid.UUID
) -> list[HistoryEntry]:
    """Each status change of a request: who and when (RUK-36 AC3)."""
    actor = employees.get_actor(session, current_user)
    org_id = actor.organization_id
    request = repository.get_request(session, org_id, request_id)
    if request is None:
        raise RequestNotFound
    if request.employee_id != actor.employee.id and not _can_decide(actor, request):
        raise Forbidden
    entries = audit.history(session, org_id, "leave_request", request.id)
    people = employees.get_employees_by_user(
        session, org_id, {e.actor_user_id for e in entries if e.actor_user_id}
    )
    return [
        HistoryEntry(
            action=e.action.removeprefix("leave_request."),
            actor=employees.full_name(people[e.actor_user_id])
            if e.actor_user_id in people
            else None,
            old_status=(e.old_value or {}).get("status"),
            new_status=(e.new_value or {}).get("status"),
            comment=(e.new_value or {}).get("comment"),
            at=e.created_at,
        )
        for e in entries
    ]


def inbox(session: Session, current_user: CurrentUser) -> list[InboxItem]:
    """Submitted requests the caller decides: their team's, and every one for HR (RUK-37)."""
    actor = employees.get_actor(session, current_user)
    org_id = actor.organization_id
    requests = repository.list_requests(
        session,
        org_id,
        statuses=("SUBMITTED",),
        approver_id=None if actor.has_any("hr") else actor.employee.id,
    )
    requests = [r for r in requests if r.employee_id != actor.employee.id]  # BR-GEN-03
    if not requests:
        return []
    names = _type_names(session, org_id)
    types = {t.id: t for t in repository.list_types(session, org_id, include_archived=True)}
    people = employees.get_employees(session, org_id, {r.employee_id for r in requests})
    items = []
    for request in sorted(requests, key=lambda r: (r.start_date, r.id)):
        employee = people[request.employee_id]
        leave_type = types[request.leave_type_id]
        available = (
            _balance(
                session, org_id, employee.id, leave_type, request.start_date.year
            ).available  # pending days are already reserved: this is what's left after approval
            if leave_type.uses_balance
            else None
        )
        items.append(
            InboxItem(
                request=_to_schema(request, names),
                employee=employees.full_name(employee),
                department=employees.department_name(session, employee),
                available_after_approval=available,
                absent_colleagues=_absent_colleagues(session, employee, request),
            )
        )
    return items


def reroute_pending(session: Session, current_user: CurrentUser, approver: Employee) -> None:
    """BR-GEN-07: requests waiting for someone just deactivated go to their own manager, and
    with none, to HR. Part of the caller's transaction."""
    for request in repository.list_requests(
        session, approver.organization_id, statuses=("SUBMITTED",), approver_id=approver.id
    ):
        new = employees.find_approver(session, approver)
        if new and new.id == request.employee_id:  # BR-GEN-03: never to the requester
            new = employees.find_approver(session, new)
        new_id = new.id if new else None
        _audit(
            session,
            current_user,
            "leave_request.reroute",
            request,
            old={"approver_employee_id": approver.id},
            new={"approver_employee_id": new_id},
        )
        request.approver_employee_id = new_id


def _absent_colleagues(session: Session, employee: Employee, request: LeaveRequest) -> list[str]:
    """Who else in the department is off, or asked to be, during the request (RUK-37 AC1)."""
    colleague_ids = employees.department_colleague_ids(session, employee)
    if not colleague_ids:
        return []
    absences = repository.list_requests(
        session,
        employee.organization_id,
        employee_ids=colleague_ids,
        statuses=HOLDING_STATUSES,
        overlapping=(request.start_date, request.end_date),
    )
    people = employees.get_employees(
        session, employee.organization_id, {a.employee_id for a in absences}
    )
    return sorted({employees.full_name(people[a.employee_id]) for a in absences})


def _decision_request(session: Session, actor: Actor, request_id: uuid.UUID) -> LeaveRequest:
    request = repository.get_request(session, actor.organization_id, request_id, for_update=True)
    if request is None:
        raise RequestNotFound
    if request.employee_id == actor.employee.id:
        raise SelfApproval  # BR-GEN-03, even for HR
    if not _can_decide(actor, request):
        raise Forbidden
    return request


def _decide(request: LeaveRequest, current_user: CurrentUser, comment: str | None) -> None:
    request.decided_by_user_id = current_user.user_id
    request.decided_at = datetime.now(UTC)
    request.decision_comment = comment


def approve(
    session: Session, current_user: CurrentUser, request_id: uuid.UUID, comment: str | None
) -> Request:
    actor = employees.get_actor(session, current_user)
    request = _decision_request(session, actor, request_id)
    comment = (comment or "").strip() or None
    _transition(session, current_user, request, "approve", comment)
    _decide(request, current_user, comment)
    session.commit()
    return _schema(session, request)


def reject(
    session: Session, current_user: CurrentUser, request_id: uuid.UUID, comment: str | None
) -> Request:
    actor = employees.get_actor(session, current_user)
    request = _decision_request(session, actor, request_id)
    comment = (comment or "").strip()
    if not comment:
        raise CommentRequired  # BR-GEN-06
    _transition(session, current_user, request, "reject", comment)
    _decide(request, current_user, comment)
    session.commit()
    return _schema(session, request)


def list_approved(session: Session, current_user: CurrentUser, year: int) -> list[ApprovedItem]:
    """Approved leave HR may cancel (RUK-39)."""
    actor = employees.get_actor(session, current_user)
    actor.require_any("hr")
    org_id = actor.organization_id
    requests = repository.list_requests(session, org_id, statuses=("APPROVED",), year=year)
    names = _type_names(session, org_id)
    people = employees.get_employees(session, org_id, {r.employee_id for r in requests})
    return [
        ApprovedItem(
            request=_to_schema(r, names), employee=employees.full_name(people[r.employee_id])
        )
        for r in requests
    ]


def hr_cancel(
    session: Session, current_user: CurrentUser, request_id: uuid.UUID, reason: str
) -> Request:
    """HR cancels approved leave, started or not, with a mandatory reason (RUK-39)."""
    actor = employees.get_actor(session, current_user)
    actor.require_any("hr")
    request = repository.get_request(session, actor.organization_id, request_id, for_update=True)
    if request is None:
        raise RequestNotFound
    reason = reason.strip()
    if not reason:
        raise CommentRequired
    _transition(session, current_user, request, "hr_cancel", reason)
    session.commit()
    return _schema(session, request)


# --- Availability, for the dashboard (RUK-48) ---------------------------------------------------

# A person's status, least to most significant. v2 adds "on_mission": append it here.
AVAILABILITY = ("present", "pending", "absent")
_REQUEST_AVAILABILITY = {"SUBMITTED": "pending", "APPROVED": "absent"}


@dataclass(frozen=True)
class Away:
    employee_id: uuid.UUID
    start_date: date
    end_date: date
    status: str
    leave_type: str


def absences(
    session: Session,
    organization_id: uuid.UUID,
    employee_ids: list[uuid.UUID],
    start: date,
    end: date,
    *,
    include_pending: bool,
) -> list[Away]:
    """Leave overlapping [start, end] for these employees. Callers decide what each viewer
    may see: pending requests and leave types are not for everyone."""
    if not employee_ids:
        return []
    statuses = HOLDING_STATUSES if include_pending else ("APPROVED",)
    requests = repository.list_requests(
        session,
        organization_id,
        employee_ids=employee_ids,
        statuses=statuses,
        overlapping=(start, end),
    )
    names = _type_names(session, organization_id)
    return [
        Away(
            r.employee_id,
            r.start_date,
            r.end_date,
            _REQUEST_AVAILABILITY[r.status],
            names.get(r.leave_type_id, ""),
        )
        for r in sorted(requests, key=lambda r: (r.start_date, r.id))
    ]


def summary_status(statuses: list[str]) -> str:
    """The most significant status in a period: absent beats pending beats present."""
    return max(statuses, key=AVAILABILITY.index, default="present")


def available_balances(
    session: Session, organization_id: uuid.UUID, employee_id: uuid.UUID, year: int
) -> list[tuple[str, float]]:
    """(leave type, available days) for every type that uses a balance (BR-LEAVE-05)."""
    return [
        (t.name, float(_balance(session, organization_id, employee_id, t, year).available))
        for t in repository.list_types(session, organization_id, include_archived=False)
        if t.uses_balance
    ]


def pending_decisions(session: Session, organization_id: uuid.UUID, approver_id: uuid.UUID) -> int:
    """Submitted requests waiting for this approver."""
    return len(
        repository.list_requests(
            session, organization_id, statuses=("SUBMITTED",), approver_id=approver_id
        )
    )
