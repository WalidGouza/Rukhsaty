"""Organization settings used by leave counting: weekly rest days and public holidays (RUK-28)."""

import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.modules.audit import service as audit
from app.modules.auth.service import CurrentUser
from app.modules.employees import service as employees
from app.modules.organizations import repository
from app.modules.organizations.models import Organization, PublicHoliday
from app.modules.organizations.schemas import HolidayIn

DEFAULT_REST_DAYS = (6, 7)  # Saturday and Sunday (BR-LEAVE-01 default, open question Q5)
SETTINGS_ROLES = ("hr", "admin")


class HolidayNotFound(DomainError):
    status_code = 404
    code = "holiday_not_found"


class HolidayExists(DomainError):
    status_code = 409
    code = "holiday_exists"


class InvalidRestDays(DomainError):
    status_code = 422
    code = "invalid_rest_days"


def get_organization(session: Session, organization_id: uuid.UUID) -> Organization:
    org = repository.get_organization(session, organization_id)
    assert org is not None, "a signed-in user always has an organization"
    return org


def today(session: Session, organization_id: uuid.UUID) -> date:
    """'Today' in the organization's timezone, not the server's."""
    tz = ZoneInfo(get_organization(session, organization_id).timezone)
    return datetime.now(tz).date()


def rest_days(session: Session, organization_id: uuid.UUID) -> frozenset[int]:
    settings = get_organization(session, organization_id).settings
    return frozenset(settings.get("weekly_rest_days", DEFAULT_REST_DAYS))


def holiday_dates(
    session: Session, organization_id: uuid.UUID, start: date, end: date
) -> set[date]:
    return {h.holiday_date for h in repository.list_holidays(session, organization_id, start, end)}


def get_rest_days(session: Session, current_user: CurrentUser) -> list[int]:
    return sorted(rest_days(session, current_user.organization_id))


def set_rest_days(session: Session, current_user: CurrentUser, days: list[int]) -> list[int]:
    employees.get_actor(session, current_user).require_any(*SETTINGS_ROLES)
    new = sorted(set(days))
    if any(d < 1 or d > 7 for d in new) or len(new) > 6:
        raise InvalidRestDays
    org = get_organization(session, current_user.organization_id)
    old = sorted(org.settings.get("weekly_rest_days", DEFAULT_REST_DAYS))
    # Reassign: JSONB changes in place are not tracked. Approved requests keep their stored days.
    org.settings = {**org.settings, "weekly_rest_days": new}
    audit.record(
        session,
        organization_id=org.id,
        actor_user_id=current_user.user_id,
        action="organization.rest_days_changed",
        entity_type="organization",
        entity_id=org.id,
        old={"weekly_rest_days": old},
        new={"weekly_rest_days": new},
    )
    session.commit()
    return new


def list_holidays(session: Session, current_user: CurrentUser, year: int) -> list[PublicHoliday]:
    return repository.list_holidays(
        session, current_user.organization_id, date(year, 1, 1), date(year, 12, 31)
    )


def _snapshot(holiday: PublicHoliday) -> dict:
    return {"date": holiday.holiday_date, "name": holiday.name}


def _check_free(session: Session, org_id: uuid.UUID, day: date, holiday_id=None) -> None:
    existing = repository.get_holiday_on(session, org_id, day)
    if existing and existing.id != holiday_id:
        raise HolidayExists


def add_holiday(session: Session, current_user: CurrentUser, body: HolidayIn) -> PublicHoliday:
    employees.get_actor(session, current_user).require_any(*SETTINGS_ROLES)
    org_id = current_user.organization_id
    _check_free(session, org_id, body.date)
    holiday = PublicHoliday(organization_id=org_id, holiday_date=body.date, name=body.name)
    session.add(holiday)
    session.flush()
    audit.record(
        session,
        organization_id=org_id,
        actor_user_id=current_user.user_id,
        action="holiday.added",
        entity_type="public_holiday",
        entity_id=holiday.id,
        new=_snapshot(holiday),
    )
    session.commit()
    return holiday


def update_holiday(
    session: Session, current_user: CurrentUser, holiday_id: uuid.UUID, body: HolidayIn
) -> PublicHoliday:
    employees.get_actor(session, current_user).require_any(*SETTINGS_ROLES)
    org_id = current_user.organization_id
    holiday = repository.get_holiday(session, org_id, holiday_id)
    if holiday is None:
        raise HolidayNotFound
    _check_free(session, org_id, body.date, holiday.id)
    old = _snapshot(holiday)
    holiday.holiday_date, holiday.name = body.date, body.name
    audit.record(
        session,
        organization_id=org_id,
        actor_user_id=current_user.user_id,
        action="holiday.changed",
        entity_type="public_holiday",
        entity_id=holiday.id,
        old=old,
        new=_snapshot(holiday),
    )
    session.commit()
    return holiday


def remove_holiday(session: Session, current_user: CurrentUser, holiday_id: uuid.UUID) -> None:
    """Holidays are settings, not records: removing one is allowed and audited."""
    employees.get_actor(session, current_user).require_any(*SETTINGS_ROLES)
    org_id = current_user.organization_id
    holiday = repository.get_holiday(session, org_id, holiday_id)
    if holiday is None:
        raise HolidayNotFound
    audit.record(
        session,
        organization_id=org_id,
        actor_user_id=current_user.user_id,
        action="holiday.removed",
        entity_type="public_holiday",
        entity_id=holiday.id,
        old=_snapshot(holiday),
    )
    session.delete(holiday)
    session.commit()
