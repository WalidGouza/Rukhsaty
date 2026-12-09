"""Home dashboard (RUK-48): the people relevant to the caller and who is away.

Each view filters on the backend by role. What a viewer may see of other people's leave:
- employee view: approved absences only, no leave type
- manager's team: pending and approved, with leave type and balances
- organization: HR sees pending and leave types; Admin sees approved absences only
"""

import uuid
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.modules.auth.service import CurrentUser
from app.modules.dashboard.schemas import (
    AvailableBalance,
    DepartmentCount,
    MyView,
    Option,
    OrganizationView,
    OrgPerson,
    Period,
    Person,
    Range,
    TeamMember,
    TeamView,
)
from app.modules.employees import service as employees
from app.modules.employees.models import Employee
from app.modules.leave import service as leave
from app.modules.leave.service import InvalidDates
from app.modules.organizations import service as organizations

DEFAULT_DAYS = 14
MAX_RANGE = timedelta(days=366)


def _range(session: Session, org_id: uuid.UUID, start: date | None, end: date | None) -> Range:
    start = start or organizations.today(session, org_id)
    end = end or start + timedelta(days=DEFAULT_DAYS)
    if end < start or end - start > MAX_RANGE:
        raise InvalidDates
    return Range(start=start, end=end)


def _people(
    session: Session,
    org_id: uuid.UUID,
    staff: list[Employee],
    period: Range,
    *,
    include_pending: bool,
    show_types: bool,
) -> dict[uuid.UUID, Person]:
    departments = employees.department_names(session, org_id)
    away = leave.absences(
        session,
        org_id,
        [e.id for e in staff],
        period.start,
        period.end,
        include_pending=include_pending,
    )
    periods: dict[uuid.UUID, list[Period]] = {e.id: [] for e in staff}
    for a in away:
        periods[a.employee_id].append(
            Period(
                start_date=a.start_date,
                end_date=a.end_date,
                status=a.status,
                leave_type=a.leave_type if show_types else None,
            )
        )
    return {
        e.id: Person(
            id=e.id,
            first_name=e.first_name,
            last_name=e.last_name,
            job_title=e.job_title,
            department=departments.get(e.department_id) if e.department_id else None,
            status=leave.summary_status([p.status for p in periods[e.id]]),
            periods=periods[e.id],
        )
        for e in staff
    }


def my_view(
    session: Session, current_user: CurrentUser, start: date | None, end: date | None
) -> MyView:
    """Everyone: my manager and my team, with approved absences only (AC 7-9)."""
    actor = employees.get_actor(session, current_user)
    org_id = actor.organization_id
    period = _range(session, org_id, start, end)
    me = actor.employee
    manager = employees.get_employee(session, org_id, me.manager_id) if me.manager_id else None
    staff = employees.team_peers(session, me) + ([manager] if manager else [])
    people = _people(session, org_id, staff, period, include_pending=False, show_types=False)
    return MyView(
        range=period,
        manager=people[manager.id] if manager else None,
        team=[people[e.id] for e in staff if e is not manager],
    )


def team_view(
    session: Session, current_user: CurrentUser, start: date | None, end: date | None
) -> TeamView:
    """Managers: direct reports only, with leave types, pending requests and balances (AC 10-12)."""
    actor = employees.get_actor(session, current_user)
    actor.require_any("manager")
    org_id = actor.organization_id
    period = _range(session, org_id, start, end)
    reports = employees.direct_reports(session, actor.employee)
    people = _people(session, org_id, reports, period, include_pending=True, show_types=True)
    return TeamView(
        range=period,
        members=[
            TeamMember(
                **people[e.id].model_dump(),
                balances=[
                    AvailableBalance(leave_type=name, available=days)
                    for name, days in leave.available_balances(
                        session, org_id, e.id, period.start.year
                    )
                ],
            )
            for e in reports
        ],
        pending_decisions=leave.pending_decisions(session, org_id, actor.employee.id),
    )


def organization_view(
    session: Session,
    current_user: CurrentUser,
    start: date | None,
    end: date | None,
    *,
    department_id: uuid.UUID | None = None,
    manager_id: uuid.UUID | None = None,
    include_deactivated: bool = False,
    query: str | None = None,
) -> OrganizationView:
    """HR and Admin: everyone, grouped by the frontend; Admin without leave details (AC 13-17)."""
    actor = employees.get_actor(session, current_user)
    actor.require_any("hr", "admin")
    hr = actor.has_any("hr")
    org_id = actor.organization_id
    period = _range(session, org_id, start, end)
    everyone = employees.all_employees(session, org_id)
    names = {e.id: employees.full_name(e) for e in everyone}
    departments = employees.department_names(session, org_id)

    needle = (query or "").strip().casefold()
    staff = [
        e
        for e in everyone
        if (include_deactivated or e.status == "active")
        and (department_id is None or e.department_id == department_id)
        and (manager_id is None or e.manager_id == manager_id)
        and (not needle or needle in employees.full_name(e).casefold())
    ]
    people = _people(session, org_id, staff, period, include_pending=hr, show_types=hr)

    # Who is away today, across the whole organization, whatever the filters (AC 17)
    today = organizations.today(session, org_id)
    active = [e for e in everyone if e.status == "active"]
    away_ids = {
        a.employee_id
        for a in leave.absences(
            session, org_id, [e.id for e in active], today, today, include_pending=False
        )
    }
    # Every department with active people, so the page can say "0 of 8 away"
    counts: dict[str | None, list[int]] = {}
    for e in active:
        name = departments.get(e.department_id) if e.department_id else None
        away, total = counts.get(name, [0, 0])
        counts[name] = [away + (e.id in away_ids), total + 1]

    manager_ids = {e.manager_id for e in everyone if e.manager_id}
    return OrganizationView(
        range=period,
        people=[
            OrgPerson(
                **people[e.id].model_dump(),
                manager_id=e.manager_id,
                manager=names.get(e.manager_id) if e.manager_id else None,
                active=e.status == "active",
            )
            for e in staff
        ],
        away_today=[
            DepartmentCount(department=name, count=n, total=total)
            for name, (n, total) in sorted(counts.items(), key=lambda kv: kv[0] or "")
        ],
        departments=[Option(id=i, name=n) for i, n in departments.items()],
        managers=sorted(
            (Option(id=i, name=names[i]) for i in manager_ids if i in names),
            key=lambda o: o.name,
        ),
    )
