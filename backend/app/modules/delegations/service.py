"""Delegations: who approves in place of an absent manager (RUK-40, BR-GEN-07)."""

import uuid

from sqlalchemy.orm import Session

from app.core.errors import DomainError, Forbidden
from app.modules.audit import service as audit
from app.modules.auth import service as auth
from app.modules.auth.service import CurrentUser
from app.modules.delegations import repository
from app.modules.delegations.models import Delegation
from app.modules.delegations.schemas import Colleague, DelegationIn
from app.modules.delegations.schemas import Delegation as DelegationOut
from app.modules.employees import service as employees
from app.modules.employees.models import Employee
from app.modules.employees.service import Actor
from app.modules.organizations import service as organizations


class DelegationNotFound(DomainError):
    status_code = 404
    code = "delegation_not_found"


class InvalidDelegate(DomainError):
    status_code = 422
    code = "invalid_delegate"


class InvalidDelegationDates(DomainError):
    status_code = 422
    code = "invalid_delegation_dates"


class DelegationOverlap(DomainError):
    status_code = 409
    code = "delegation_overlap"


def _can_approve(session: Session, org_id: uuid.UUID) -> dict[uuid.UUID, Employee]:
    """Active employees who can sign in: only they can stand in for someone."""
    staff = [
        e for e in employees.all_employees(session, org_id) if e.status == "active" and e.user_id
    ]
    users = auth.get_users(session, org_id, {e.user_id for e in staff})
    return {e.id: e for e in staff if users[e.user_id].status == "active"}


def active_delegates(session: Session, org_id: uuid.UUID) -> dict[uuid.UUID, uuid.UUID]:
    """Manager → the colleague standing in for them today."""
    today = organizations.today(session, org_id)
    current = repository.list_delegations(session, org_id, today, today)
    if not current:
        return {}
    able = _can_approve(session, org_id)
    return {
        d.manager_employee_id: d.delegate_employee_id
        for d in current
        if d.delegate_employee_id in able
    }


def _actor(session: Session, current_user: CurrentUser) -> Actor:
    actor = employees.get_actor(session, current_user)
    actor.require_any("manager", "hr")
    return actor


def _audit(session, current_user, action, delegation: Delegation) -> None:
    audit.record(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action=f"delegation.{action}",
        entity_type="delegation",
        entity_id=delegation.id,
        old={"cancelled": False} if delegation.cancelled else None,
        new={
            "manager_employee_id": delegation.manager_employee_id,
            "delegate_employee_id": delegation.delegate_employee_id,
            "start_date": delegation.start_date,
            "end_date": delegation.end_date,
            "cancelled": delegation.cancelled,
        },
    )


def _to_schema(delegation: Delegation, people: dict[uuid.UUID, Employee]) -> DelegationOut:
    return DelegationOut(
        id=delegation.id,
        manager=employees.full_name(people[delegation.manager_employee_id]),
        delegate=employees.full_name(people[delegation.delegate_employee_id]),
        start_date=delegation.start_date,
        end_date=delegation.end_date,
    )


def list_delegations(session: Session, current_user: CurrentUser) -> list[DelegationOut]:
    """Current and coming ones: their own for a manager, everyone's for HR."""
    actor = _actor(session, current_user)
    org_id = actor.organization_id
    rows = repository.list_delegations(
        session,
        org_id,
        organizations.today(session, org_id),
        manager_id=None if actor.has_any("hr") else actor.employee.id,
    )
    people = {e.id: e for e in employees.all_employees(session, org_id)}
    return [_to_schema(d, people) for d in rows]


def list_colleagues(session: Session, current_user: CurrentUser) -> list[Colleague]:
    actor = _actor(session, current_user)
    org_id = actor.organization_id
    manager_ids = {e.manager_id for e in employees.all_employees(session, org_id)}
    return [
        Colleague(id=e.id, name=employees.full_name(e), manages=e.id in manager_ids)
        for e in _can_approve(session, org_id).values()
    ]


def create(session: Session, current_user: CurrentUser, body: DelegationIn) -> DelegationOut:
    """A manager for themselves, HR for anyone."""
    actor = _actor(session, current_user)
    org_id = actor.organization_id
    manager_id = body.manager_id or actor.employee.id
    if manager_id != actor.employee.id:
        actor.require_any("hr")
    today = organizations.today(session, org_id)
    if body.end_date < body.start_date or body.end_date < today:
        raise InvalidDelegationDates
    manager = employees.get_employee(session, org_id, manager_id)
    if manager is None or manager.status != "active":
        raise employees.EmployeeNotFound
    able = _can_approve(session, org_id)
    if body.delegate_id not in able or body.delegate_id == manager_id:
        raise InvalidDelegate
    repository.lock_manager(session, org_id, manager_id)
    if repository.list_delegations(
        session, org_id, body.start_date, body.end_date, manager_id=manager_id
    ):
        raise DelegationOverlap
    delegation = Delegation(
        organization_id=org_id,
        manager_employee_id=manager_id,
        delegate_employee_id=body.delegate_id,
        start_date=body.start_date,
        end_date=body.end_date,
        cancelled=False,
    )
    session.add(delegation)
    session.flush()
    _audit(session, current_user, "created", delegation)
    out = _to_schema(delegation, {**able, manager_id: manager})
    session.commit()
    return out


def cancel(session: Session, current_user: CurrentUser, delegation_id: uuid.UUID) -> None:
    actor = _actor(session, current_user)
    delegation = repository.get_delegation(session, actor.organization_id, delegation_id)
    if delegation is None or delegation.cancelled:
        raise DelegationNotFound
    if delegation.manager_employee_id != actor.employee.id and not actor.has_any("hr"):
        raise Forbidden
    delegation.cancelled = True
    _audit(session, current_user, "cancelled", delegation)
    session.commit()
