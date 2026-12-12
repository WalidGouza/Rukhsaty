"""Leave: types, balances and the leave request workflow. The reference module for v1.

Every public function takes the caller, checks permissions, applies the business rules (BR-xx),
writes the audit entry and commits, in that order and in one transaction."""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.errors import DomainError, Forbidden
from app.modules.audit import service as audit
from app.modules.auth.service import CurrentUser
from app.modules.delegations import service as delegations
from app.modules.employees import service as employees
from app.modules.employees.models import Employee
from app.modules.employees.service import Actor
from app.modules.leave import repository
from app.modules.leave.default_types import DEFAULT_TYPES
from app.modules.leave.models import LeaveBalanceEntry, LeaveDocument, LeaveRequest, LeaveType
from app.modules.leave.repository import HOLDING_STATUSES
from app.modules.leave.schemas import (
    AdjustmentIn,
    ApprovedItem,
    Balance,
    BalanceEntry,
    CarriedOver,
    CoverageDay,
    HistoryEntry,
    InboxItem,
    LeaveTypeIn,
    OldDays,
    OpeningBalanceIn,
    Register,
    RegisterRow,
    Request,
    RequestIn,
)
from app.modules.notifications import service as notifications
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
TO_APPROVE = "leave_to_approve"  # the notification of a request waiting for a decision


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


class AnnualTypeExists(DomainError):
    status_code = 409
    code = "annual_type_exists"


class MonthNotOver(DomainError):
    status_code = 422
    code = "month_not_over"


class AccrualRateNotHalfDay(DomainError):
    status_code = 422
    code = "accrual_rate_not_half_day"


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


class DocumentRequired(DomainError):
    status_code = 422
    code = "document_required"


class DocumentNotFound(DomainError):
    status_code = 404
    code = "document_not_found"


class DocumentType(DomainError):
    status_code = 422
    code = "document_type"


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


def _check_one_annual_type(session, org_id, body: LeaveTypeIn, type_id=None) -> None:
    existing = repository.get_annual_type(session, org_id)
    if body.is_annual and existing and existing.id != type_id:
        raise AnnualTypeExists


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
    _check_one_annual_type(session, org_id, body)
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
    _check_one_annual_type(session, org_id, body, leave_type.id)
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


# --- Balances (RUK-30, -31, -33, -34; BR-LEAVE-05, -07, -13) ------------------------------------


def _balance(
    session: Session, org_id: uuid.UUID, employee_id: uuid.UUID, leave_type: LeaveType, year: int
) -> Balance:
    entries = repository.list_entries(
        session, org_id, employee_id=employee_id, type_id=leave_type.id
    )
    held = repository.list_held_days(
        session, org_id, employee_id=employee_id, type_id=leave_type.id
    )

    def left_at_end_of(y: int) -> Decimal:
        """BR-LEAVE-07: unused days carry over, so the balance never restarts."""
        earned = sum((e.days for e in entries if e.period <= y), Decimal(0))
        return earned - sum((h.days for h in held if h.year <= y), Decimal(0))

    def total(*kinds: str) -> Decimal:
        return sum((e.days for e in entries if e.period == year and e.kind in kinds), Decimal(0))

    def held_days(status: str) -> Decimal:
        return sum((h.days for h in held if h.year == year and h.status == status), Decimal(0))

    left = left_at_end_of(year)
    # Leave already held in a later year may need days earned by this one
    available = min([left, *(left_at_end_of(h.year) for h in held if h.year > year)])
    uses_balance = leave_type.uses_balance
    return Balance(
        leave_type_id=leave_type.id,
        leave_type=leave_type.name,
        uses_balance=uses_balance,
        carried_over=left_at_end_of(year - 1) if uses_balance else 0,
        opening=total("opening"),
        accrued=total("accrual", "seniority"),
        adjustments=total("adjustment", "carry_over", "expiry"),
        approved=held_days("APPROVED"),
        pending=held_days("SUBMITTED"),
        reserved_later=left - available if uses_balance else 0,
        available=available if uses_balance else None,
        entries=[BalanceEntry.model_validate(e) for e in entries if e.period == year],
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


def _adjustable(session: Session, org_id: uuid.UUID, employee_id, type_id) -> LeaveType:
    """The type, once sure that this employee can have a balance of it. Locks the balance."""
    if employees.get_employee(session, org_id, employee_id) is None:
        raise EmployeeNotFound
    leave_type = _get_type(session, org_id, type_id)
    if not leave_type.uses_balance:
        raise LeaveTypeHasNoBalance
    repository.lock(session, employee_id)
    return leave_type


def _add_entry(
    session: Session,
    actor_user_id: uuid.UUID | None,
    action: str,
    entry: LeaveBalanceEntry,
    old: dict | None = None,
    new: dict | None = None,
) -> None:
    """Adds to the ledger and audits it (BR-GEN-02)."""
    entry.created_by_user_id = actor_user_id
    session.add(entry)
    session.flush()
    fields = ("employee_id", "leave_type_id", "period", "kind", "days", "reason")
    audit.record(
        session,
        organization_id=entry.organization_id,
        actor_user_id=actor_user_id,
        action=action,
        entity_type="leave_balance_entry",
        entity_id=entry.id,
        old=old,
        new={field: getattr(entry, field) for field in fields} | (new or {}),
    )


def set_opening_balance(
    session: Session, current_user: CurrentUser, body: OpeningBalanceIn
) -> Balance:
    """Setting it again adds a correcting entry; ledger entries are never overwritten."""
    employees.get_actor(session, current_user).require_any("hr")
    org_id = current_user.organization_id
    leave_type = _adjustable(session, org_id, body.employee_id, body.leave_type_id)
    openings = [
        e.days
        for e in repository.list_entries(
            session, org_id, employee_id=body.employee_id, type_id=leave_type.id
        )
        if e.kind == "opening" and e.period == body.period
    ]
    current = sum(openings, Decimal(0))
    if body.days != current:
        _add_entry(
            session,
            current_user.user_id,
            "balance.opening_set",
            LeaveBalanceEntry(
                organization_id=org_id,
                employee_id=body.employee_id,
                leave_type_id=leave_type.id,
                period=body.period,
                kind="opening",
                days=body.days - current,
                reason=body.reason or ("Correction" if openings else None),
            ),
            old={"opening": current},
            new={"opening": body.days},
        )
        session.commit()
    return _balance(session, org_id, body.employee_id, leave_type, body.period)


def adjust_balance(session: Session, current_user: CurrentUser, body: AdjustmentIn) -> Balance:
    """BR-LEAVE-13: HR adds or removes days, with a reason. A correction may go below zero."""
    employees.get_actor(session, current_user).require_any("hr")
    org_id = current_user.organization_id
    leave_type = _adjustable(session, org_id, body.employee_id, body.leave_type_id)
    year = organizations.today(session, org_id).year
    _add_entry(
        session,
        current_user.user_id,
        "balance.adjusted",
        LeaveBalanceEntry(
            organization_id=org_id,
            employee_id=body.employee_id,
            leave_type_id=leave_type.id,
            period=year,
            kind="adjustment",
            days=body.days,
            reason=body.reason,
        ),
    )
    session.commit()
    return _balance(session, org_id, body.employee_id, leave_type, year)


def _left_from(entries: list[LeaveBalanceEntry], taken: Decimal, last: int) -> Decimal:
    """Days earned up to that year and still there: the oldest days are taken first."""
    earned = sum((e.days for e in entries if e.period <= last), Decimal(0))
    removed = sum(
        (e.days for e in entries if e.period > last and e.kind == "adjustment" and e.days < 0),
        Decimal(0),
    )
    return max(Decimal(0), earned + removed - taken)


def old_days(session: Session, current_user: CurrentUser) -> list[OldDays]:
    """BR-LEAVE-07: the days HR decides about, as the app never removes any. Those earned two
    years ago or more, or carried over above the type's limit."""
    employees.get_actor(session, current_user).require_any("hr")
    org_id = current_user.organization_id
    year = organizations.today(session, org_id).year
    entries: dict[tuple, list[LeaveBalanceEntry]] = {}
    for e in repository.list_entries(session, org_id):
        entries.setdefault((e.employee_id, e.leave_type_id), []).append(e)
    taken: dict[tuple, Decimal] = {}
    for h in repository.list_held_days(session, org_id):
        key = (h.employee_id, h.leave_type_id)
        taken[key] = taken.get(key, Decimal(0)) + h.days
    types = {t.id: t for t in repository.list_types(session, org_id, include_archived=False)}
    people = {e.id: e for e in employees.all_employees(session, org_id) if e.status == "active"}
    rows = []
    for (employee_id, type_id), mine in entries.items():
        leave_type = types.get(type_id)
        if employee_id not in people or leave_type is None or not leave_type.uses_balance:
            continue
        used = taken.get((employee_id, type_id), Decimal(0))
        old, carried = _left_from(mine, used, year - 2), _left_from(mine, used, year - 1)
        limit = leave_type.carry_over_limit
        if old > 0 or (limit is not None and carried > limit):
            rows.append(
                OldDays(
                    employee_id=employee_id,
                    leave_type_id=type_id,
                    employee=employees.full_name(people[employee_id]),
                    leave_type=leave_type.name,
                    old_days=old,
                    carried_over=carried,
                    carry_over_limit=limit,
                )
            )
    return sorted(rows, key=lambda row: (-row.old_days, row.employee))


# --- Monthly accrual (RUK-32; BR-LEAVE-06) ------------------------------------------------------

SENIORITY_STEP_YEARS = 5
SENIORITY_DAYS = Decimal("1.5")
MAX_DAYS_PER_YEAR = Decimal(30)


def _seniority_days(hired: date, month: date, rate: Decimal) -> Decimal:
    """The extra days due in that month: on each hire anniversary from the 5th."""
    if hired.month != month.month:
        return Decimal(0)
    due = (month.year - hired.year) // SENIORITY_STEP_YEARS * SENIORITY_DAYS
    return max(Decimal(0), min(due, MAX_DAYS_PER_YEAR - 12 * rate))


def accrue_month(
    session: Session, org_id: uuid.UUID, month: date, actor_user_id: uuid.UUID | None = None
) -> int:
    """Adds the days earned in a finished month; returns how many entries it added. Run again, it
    adds only what is missing. Other months are left alone: an opening balance may include them."""
    month = month.replace(day=1)
    if month >= organizations.today(session, org_id).replace(day=1):
        raise MonthNotOver
    next_month = (month + timedelta(days=31)).replace(day=1)
    repository.lock(session, org_id)
    done = {
        (e.employee_id, e.leave_type_id, e.kind)
        for e in repository.list_entries(session, org_id, accrual_month=month)
    }
    staff = [
        e
        for e in employees.all_employees(session, org_id)
        if e.status == "active" and e.hire_date < next_month
    ]
    added = 0
    for leave_type in repository.list_types(session, org_id, include_archived=False):
        rate = leave_type.accrual_days_per_month
        if not leave_type.uses_balance or not rate:
            continue
        if rate % HALF:
            raise AccrualRateNotHalfDay  # the ledger would round it
        for employee in staff:
            due = {"accrual": (rate, f"{month:%m/%Y}")}
            if leave_type.is_annual:
                extra = _seniority_days(employee.hire_date, month, rate)
                due["seniority"] = (extra, "Ancienneté")
            for kind, (days, reason) in due.items():
                if days > 0 and (employee.id, leave_type.id, kind) not in done:
                    entry = LeaveBalanceEntry(
                        organization_id=org_id,
                        employee_id=employee.id,
                        leave_type_id=leave_type.id,
                        period=month.year,
                        kind=kind,
                        days=days,
                        reason=reason,
                        accrual_month=month,
                    )
                    _add_entry(session, actor_user_id, "balance.accrued", entry)
                    added += 1
    session.commit()
    return added


def run_accrual(session: Session, current_user: CurrentUser, month: date) -> int:
    """HR starts the monthly accrual by hand."""
    employees.get_actor(session, current_user).require_any("hr")
    return accrue_month(session, current_user.organization_id, month, current_user.user_id)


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
        has_document=request.has_document,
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
    if action != "submit":
        notifications.settle(session, request.organization_id, request.id, TO_APPROVE)


def _notify(
    session: Session, request: LeaveRequest, kind: str, user_ids: set[uuid.UUID | None]
) -> None:
    """RUK-43. Comments and reasons are left out: they stay on the request."""
    org_id = request.organization_id
    employee = employees.get_employee(session, org_id, request.employee_id)
    notifications.notify(
        session,
        org_id,
        user_ids - {None},  # no account
        kind,
        request.id,
        {
            "employee": employees.full_name(employee),
            "leave_type": _get_type(session, org_id, request.leave_type_id).name,
            "start_date": request.start_date.isoformat(),
            "end_date": request.end_date.isoformat(),
            "start_half": request.start_half,
            "end_half": request.end_half,
        },
    )


def _user_ids_or_hr(
    session: Session, org_id: uuid.UUID, employee: Employee | None, requester: Employee
) -> set[uuid.UUID]:
    """That employee's account, or all of HR without one. Never the requester."""
    if employee and employee.user_id:
        return {employee.user_id} - {requester.user_id}
    return employees.users_with_role(session, org_id, "hr") - {requester.user_id}


def _notify_deciders(session: Session, request: LeaveRequest) -> None:
    org_id = request.organization_id
    decider_id = _stand_in(session, request, delegations.active_delegates(session, org_id))
    people = employees.get_employees(session, org_id, {request.employee_id, decider_id} - {None})
    requester = people[request.employee_id]
    users = _user_ids_or_hr(session, org_id, people.get(decider_id), requester)
    _notify(session, request, TO_APPROVE, users)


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
    document = repository.get_document(session, actor.organization_id, request.id)
    if document:
        _delete_document(session, document, current_user.user_id, "removed")
    session.delete(request)
    session.commit()


# --- Supporting documents (RUK-52; BR-LEAVE-09, decision 0006) ----------------------------------

# What the file starts with → its type and extension. Its name and declared type prove nothing.
DOCUMENT_TYPES = {
    b"%PDF-": ("application/pdf", "pdf"),
    b"\xff\xd8\xff": ("image/jpeg", "jpg"),
    b"\x89PNG\r\n\x1a\n": ("image/png", "png"),
}


def _audit_document(session, document: LeaveDocument, user_id, action: str) -> None:
    audit.record(
        session,
        organization_id=document.organization_id,
        actor_user_id=user_id,
        action=f"leave_document.{action}",
        entity_type="leave_document",
        entity_id=document.id,
        new={"leave_request_id": document.leave_request_id},
    )


def _delete_document(session, document: LeaveDocument, user_id, action: str) -> None:
    _audit_document(session, document, user_id, action)
    repository.delete_document(session, document)


def _own_draft(session: Session, current_user: CurrentUser, request_id: uuid.UUID) -> LeaveRequest:
    actor = employees.get_actor(session, current_user)
    request = _own_request(session, actor, request_id, for_update=True)
    if request.status != "DRAFT":
        raise NotADraft
    return request


def save_document(
    session: Session, current_user: CurrentUser, request_id: uuid.UUID, content: bytes
) -> None:
    """One per request: a new one replaces it."""
    request = _own_draft(session, current_user, request_id)
    kind = next((t for start, (t, _) in DOCUMENT_TYPES.items() if content.startswith(start)), None)
    if kind is None:
        raise DocumentType
    document = repository.get_document(session, request.organization_id, request.id)
    action = "replaced" if document else "added"
    if document is None:
        document = LeaveDocument(
            organization_id=request.organization_id, leave_request_id=request.id
        )
        session.add(document)
    document.content_type, document.content = kind, content
    session.flush()
    _audit_document(session, document, current_user.user_id, action)
    session.commit()


def remove_document(session: Session, current_user: CurrentUser, request_id: uuid.UUID) -> None:
    request = _own_draft(session, current_user, request_id)
    document = repository.get_document(session, request.organization_id, request.id)
    if document is None:
        raise DocumentNotFound
    _delete_document(session, document, current_user.user_id, "removed")
    session.commit()


def open_document(
    session: Session, current_user: CurrentUser, request_id: uuid.UUID
) -> tuple[bytes, str, str]:
    """The file, its type and a name for it. For the employee, and HR once it is submitted:
    managers and delegates only see that there is one."""
    actor = employees.get_actor(session, current_user)
    request = repository.get_request(session, actor.organization_id, request_id)
    if request is None:
        raise RequestNotFound
    own = request.employee_id == actor.employee.id
    if not own and (not actor.has_any("hr") or request.status == "DRAFT"):
        raise Forbidden
    document = repository.get_document(session, actor.organization_id, request.id)
    if document is None:
        raise DocumentNotFound
    content, kind = document.content, document.content_type
    _audit_document(session, document, current_user.user_id, "opened")
    session.commit()
    extension = dict(DOCUMENT_TYPES.values())[kind]
    return content, kind, f"justificatif.{extension}"


def purge_documents(session: Session, org_id: uuid.UUID) -> int:
    """Deletes those whose leave ended 12 months ago or more. The request stays."""
    today = organizations.today(session, org_id)
    # The day before a 29 February that the previous year doesn't have
    day = today if (today.month, today.day) != (2, 29) else today - timedelta(days=1)
    documents = repository.list_documents_ended_by(session, org_id, day.replace(year=day.year - 1))
    for document in documents:
        _delete_document(session, document, None, "expired")
    session.commit()
    return len(documents)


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
    repository.lock(session, actor.employee.id)
    request = _own_request(session, actor, request_id, for_update=True)
    if request.status != "DRAFT":
        raise InvalidTransition
    leave_type = _usable_type(session, org_id, request.leave_type_id)
    # Recounted with today's settings: holiday or rest-day changes apply from now on (RUK-28)
    days = _working_days(session, org_id, leave_type, request)
    _check_not_in_past(session, org_id, leave_type, request.start_date)

    above = leave_type.document_above_days
    needs_document = leave_type.requires_document and (above is None or days > above)
    if needs_document and not request.has_document:
        raise DocumentRequired  # BR-LEAVE-09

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
    _notify_deciders(session, request)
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
    was_approved = request.status == "APPROVED"
    _transition(session, current_user, request, "cancel")
    if was_approved:
        manager = employees.find_approver(session, actor.employee)
        users = _user_ids_or_hr(session, actor.organization_id, manager, actor.employee)
        _notify(session, request, "team_leave_cancelled", users)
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


def _decides(
    session: Session,
    employee_id: uuid.UUID,
    request: LeaveRequest,
    delegates: dict[uuid.UUID, uuid.UUID],
) -> bool:
    """BR-GEN-07: the request's approver, or today whoever stands in for them."""
    return employee_id in (
        request.approver_employee_id,
        _stand_in(session, request, delegates),
    )


def _stand_in(
    session: Session, request: LeaveRequest, delegates: dict[uuid.UUID, uuid.UUID]
) -> uuid.UUID | None:
    """Who the request goes to today: its approver, or their delegate. None means HR."""
    approver_id = request.approver_employee_id
    delegate_id = delegates.get(approver_id, approver_id)
    if delegate_id is None or delegate_id != request.employee_id:
        return delegate_id
    # BR-GEN-03: the delegate's own request goes to the next approver instead
    approver = employees.get_employee(session, request.organization_id, approver_id)
    following = employees.find_approver(session, approver)
    if following and following.id == request.employee_id:
        following = employees.find_approver(session, following)
    return following.id if following else None


def _can_decide(session: Session, actor: Actor, request: LeaveRequest) -> bool:
    return actor.has_any("hr") or _decides(
        session,
        actor.employee.id,
        request,
        delegations.active_delegates(session, actor.organization_id),
    )


def _waiting_for(session: Session, org_id: uuid.UUID, employee_id: uuid.UUID) -> list[LeaveRequest]:
    """Submitted requests this employee decides today, as approver or delegate."""
    delegates = delegations.active_delegates(session, org_id)
    return [
        r
        for r in repository.list_requests(session, org_id, statuses=("SUBMITTED",))
        if r.employee_id != employee_id and _decides(session, employee_id, r, delegates)
    ]


def request_history(
    session: Session, current_user: CurrentUser, request_id: uuid.UUID
) -> list[HistoryEntry]:
    """Each status change of a request: who and when (RUK-36 AC3)."""
    actor = employees.get_actor(session, current_user)
    org_id = actor.organization_id
    request = repository.get_request(session, org_id, request_id)
    if request is None:
        raise RequestNotFound
    if request.employee_id != actor.employee.id and not _can_decide(session, actor, request):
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
    """Submitted requests the caller decides: their team's, those of a manager they stand in
    for, and every one for HR (RUK-37, RUK-40)."""
    actor = employees.get_actor(session, current_user)
    org_id = actor.organization_id
    if actor.has_any("hr"):
        requests = repository.list_requests(session, org_id, statuses=("SUBMITTED",))
        requests = [r for r in requests if r.employee_id != actor.employee.id]  # BR-GEN-03
    else:
        requests = _waiting_for(session, org_id, actor.employee.id)
    if not requests:
        return []
    names = _type_names(session, org_id)
    types = {t.id: t for t in repository.list_types(session, org_id, include_archived=True)}
    people = employees.get_employees(session, org_id, {r.employee_id for r in requests})
    items = []
    for request in sorted(requests, key=lambda r: (r.start_date, r.id)):
        employee = people[request.employee_id]
        leave_type = types[request.leave_type_id]
        department = employees.department_of(session, employee)
        limit = department.max_absent if department else None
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
                department=department.name if department else None,
                available_after_approval=available,
                absent_colleagues=_absent_colleagues(session, employee, request),
                max_absent=limit,
                coverage=_coverage(session, employee, request, limit) if limit is not None else [],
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
        notifications.settle(session, request.organization_id, request.id, TO_APPROVE)
        _notify_deciders(session, request)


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


def _coverage(
    session: Session, employee: Employee, request: LeaveRequest, limit: int
) -> list[CoverageDay]:
    """BR-LEAVE-12: the working days when approving would leave more people of the department
    absent than its threshold. Only approved leave counts, and half a day counts as a day."""
    org_id = employee.organization_id
    ids = employees.department_colleague_ids(session, employee)
    people = employees.get_employees(session, org_id, {*ids, employee.id})
    active = [i for i in ids if people[i].status == "active"]
    away = absences(
        session, org_id, active, request.start_date, request.end_date, include_pending=False
    )
    rest = organizations.rest_days(session, org_id)
    holidays = organizations.holiday_dates(session, org_id, request.start_date, request.end_date)
    days = []
    for offset in range((request.end_date - request.start_date).days + 1):
        day = request.start_date + timedelta(days=offset)
        if day.isoweekday() in rest or day in holidays:
            continue
        absent = {a.employee_id for a in away if a.start_date <= day <= a.end_date}
        absent.add(employee.id)
        if len(absent) > limit:
            names = sorted(employees.full_name(people[i]) for i in absent)
            days.append(CoverageDay(day=day, absent=names))
    return days


def _decision_request(session: Session, actor: Actor, request_id: uuid.UUID) -> LeaveRequest:
    request = repository.get_request(session, actor.organization_id, request_id, for_update=True)
    if request is None:
        raise RequestNotFound
    if request.employee_id == actor.employee.id:
        raise SelfApproval  # BR-GEN-03, even for HR
    if not _can_decide(session, actor, request):
        raise Forbidden
    return request


def _notify_requester(session: Session, request: LeaveRequest, kind: str) -> None:
    employee = employees.get_employee(session, request.organization_id, request.employee_id)
    _notify(session, request, kind, {employee.user_id})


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
    _notify_requester(session, request, "leave_approved")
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
    _notify_requester(session, request, "leave_rejected")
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
    employee = employees.get_employee(session, actor.organization_id, request.employee_id)
    manager = employees.find_approver(session, employee)
    # Nobody is told about what they did themselves
    _notify(session, request, "leave_cancelled", {employee.user_id} - {actor.user_id})
    _notify(
        session,
        request,
        "team_leave_cancelled",
        ({manager.user_id} if manager else set()) - {actor.user_id, employee.user_id},
    )
    session.commit()
    return _schema(session, request)


# --- The annual leave register (RUK-51; BR-LEAVE-15) --------------------------------------------

NOTICE = timedelta(days=30)


def register(session: Session, current_user: CurrentUser, year: int) -> Register:
    """Annual leave that starts in the year, still approved or cancelled since."""
    employees.get_actor(session, current_user).require_any("hr")
    org_id = current_user.organization_id
    types = repository.list_types(session, org_id, include_archived=True)
    type_ids = [t.id for t in types if t.is_annual]
    people = {e.id: e for e in employees.all_employees(session, org_id)}
    departments = employees.department_names(session, org_id)
    tz = ZoneInfo(organizations.get_organization(session, org_id).timezone)

    rows = []
    for r in repository.list_requests(
        session, org_id, statuses=("APPROVED", "CANCELLED"), year=year, type_ids=type_ids
    ):
        if r.decided_at is None:  # cancelled before anyone approved it
            continue
        approved_on = r.decided_at.astimezone(tz).date()
        rows.append(
            RegisterRow(
                employee=employees.full_name(people[r.employee_id]),
                department=departments.get(people[r.employee_id].department_id),
                start_date=r.start_date,
                end_date=r.end_date,
                start_half=r.start_half,
                end_half=r.end_half,
                working_days=r.working_days,
                approved_on=approved_on,
                cancelled=r.status == "CANCELLED",
                short_notice=r.start_date - approved_on < NOTICE,
            )
        )

    carried: dict[uuid.UUID, Decimal] = {}
    for type_id in type_ids:
        for e in repository.list_entries(session, org_id, type_id=type_id):
            if e.period < year:
                carried[e.employee_id] = carried.get(e.employee_id, Decimal(0)) + e.days
        for h in repository.list_held_days(session, org_id, type_id=type_id):
            if h.year < year:
                carried[h.employee_id] = carried.get(h.employee_id, Decimal(0)) - h.days
    return Register(
        rows=sorted(rows, key=lambda row: (row.start_date, row.employee)),
        carried_over=[
            CarriedOver(
                employee=employees.full_name(e),
                department=departments.get(e.department_id),
                days=carried[e.id],
            )
            for e in people.values()
            if carried.get(e.id)
        ],
    )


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
    return len(_waiting_for(session, organization_id, approver_id))
