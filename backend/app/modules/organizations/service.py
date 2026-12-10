"""Organization settings used by leave counting: weekly rest days and public holidays (RUK-28)."""

import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.modules.audit import service as audit
from app.modules.auth.service import CurrentUser
from app.modules.employees import service as employees
from app.modules.organizations import holidays as calendar
from app.modules.organizations import repository
from app.modules.organizations.models import MAX_HOLIDAY_DAYS, Organization, PublicHoliday
from app.modules.organizations.schemas import Holiday, HolidayIn

DEFAULT_REST_DAYS = (6, 7)  # Saturday and Sunday (BR-LEAVE-01 default, open question Q5)
SETTINGS_ROLES = ("hr", "admin")


class HolidayNotFound(DomainError):
    status_code = 404
    code = "holiday_not_found"


class HolidayExists(DomainError):
    status_code = 409
    code = "holiday_exists"


class HolidayYear(DomainError):
    status_code = 422
    code = "holiday_year"


class HolidayIsDefault(DomainError):
    status_code = 409
    code = "holiday_is_default"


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


def _fill_year(session: Session, org_id: uuid.UUID, year: int) -> None:
    """Adds what the year still lacks: the Moroccan defaults and the company's yearly holidays,
    with the number of days the company last chose. Part of the caller's transaction."""
    present: set[str] = set()
    latest: dict[str, PublicHoliday] = {}  # each series as it last was before that year
    for holiday in repository.list_series(session, org_id):
        if holiday.holiday_date.year == year:
            present.add(holiday.series)
        elif holiday.holiday_date.year < year:
            latest[holiday.series] = holiday

    rows = [
        {
            "holiday_date": d.date,
            "name": d.name,
            "days": latest[d.series].days if d.series in latest else d.days,
            "estimated": d.estimated,
            "series": d.series,
        }
        for d in calendar.defaults(year)
    ]
    for series, holiday in latest.items():
        if calendar.kind(series) is None:
            try:
                day = holiday.holiday_date.replace(year=year)
            except ValueError:  # 29 February
                continue
            rows.append(
                {
                    "holiday_date": day,
                    "name": holiday.name,
                    "days": holiday.days,
                    "estimated": False,
                    "series": series,
                }
            )
    missing = [{**r, "organization_id": org_id} for r in rows if r["series"] not in present]
    if missing:
        repository.add_missing_holidays(session, missing)


def holiday_dates(
    session: Session, organization_id: uuid.UUID, start: date, end: date
) -> set[date]:
    """Every day off between start and end, however many days each holiday lasts."""
    first = start - timedelta(days=MAX_HOLIDAY_DAYS - 1)  # it may have started before
    for year in range(first.year, end.year + 1):
        _fill_year(session, organization_id, year)
    days = {
        h.holiday_date + timedelta(days=i)
        for h in repository.list_holidays(session, organization_id, first, end)
        for i in range(h.days)
    }
    return {d for d in days if start <= d <= end}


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


def _schema(holiday: PublicHoliday) -> Holiday:
    kind = calendar.kind(holiday.series)
    return Holiday(
        id=holiday.id,
        date=holiday.holiday_date,
        name=holiday.name,
        days=holiday.days,
        yearly=holiday.series is not None and kind is None,
        estimated=holiday.estimated,
        kind=kind,
    )


def list_holidays(session: Session, current_user: CurrentUser, year: int) -> list[Holiday]:
    org_id = current_user.organization_id
    _fill_year(session, org_id, year)
    session.commit()
    holidays = repository.list_holidays(session, org_id, date(year, 1, 1), date(year, 12, 31))
    return [_schema(h) for h in holidays]


def _audit(session, current_user, action, holiday, *, old=None, new=None) -> None:
    audit.record(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action=action,
        entity_type="public_holiday",
        entity_id=holiday.id,
        old=old,
        new=new,
    )


def _snapshot(holiday: PublicHoliday) -> dict:
    return _schema(holiday).model_dump(exclude={"id", "kind"})


def _check_free(session: Session, org_id: uuid.UUID, day: date, holiday_id=None) -> None:
    on_day = repository.list_holidays(session, org_id, day, day)
    if any(h.id != holiday_id for h in on_day):
        raise HolidayExists


def _get_holiday(
    session: Session, current_user: CurrentUser, holiday_id: uuid.UUID
) -> PublicHoliday:
    """The holiday to change. HR and Admin only."""
    employees.get_actor(session, current_user).require_any(*SETTINGS_ROLES)
    holiday = repository.get_holiday(session, current_user.organization_id, holiday_id)
    if holiday is None:
        raise HolidayNotFound
    return holiday


def add_holiday(session: Session, current_user: CurrentUser, body: HolidayIn) -> Holiday:
    employees.get_actor(session, current_user).require_any(*SETTINGS_ROLES)
    org_id = current_user.organization_id
    _fill_year(session, org_id, body.date.year)
    _check_free(session, org_id, body.date)
    holiday = PublicHoliday(
        organization_id=org_id,
        holiday_date=body.date,
        name=body.name,
        days=body.days,
        series=uuid.uuid4().hex if body.yearly else None,
    )
    session.add(holiday)
    session.flush()
    _audit(session, current_user, "holiday.added", holiday, new=_snapshot(holiday))
    session.commit()
    return _schema(holiday)


def update_holiday(
    session: Session, current_user: CurrentUser, holiday_id: uuid.UUID, body: HolidayIn
) -> Holiday:
    holiday = _get_holiday(session, current_user, holiday_id)
    org_id = current_user.organization_id
    is_default = calendar.kind(holiday.series) is not None
    if holiday.series and body.date.year != holiday.holiday_date.year:
        raise HolidayYear  # that year would get it a second time
    if not is_default and body.date != holiday.holiday_date:
        _check_free(session, org_id, body.date, holiday.id)

    old = _snapshot(holiday)
    # The change holds for the years already filled in after this one
    if holiday.series:
        for later in repository.list_series(session, org_id, holiday.series):
            if later.holiday_date <= holiday.holiday_date:
                continue
            if not is_default:
                session.delete(later)  # filled in again from this one, if it still repeats
            elif later.days != body.days:
                before = _snapshot(later)
                later.days = body.days
                _audit(
                    session,
                    current_user,
                    "holiday.changed",
                    later,
                    old=before,
                    new=_snapshot(later),
                )
    holiday.holiday_date, holiday.days = body.date, body.days
    if is_default:
        holiday.estimated = body.estimated
    else:
        holiday.name = body.name
        if body.yearly and holiday.series is None:
            holiday.series = uuid.uuid4().hex
        elif holiday.series and not body.yearly:
            session.flush()
            for same in repository.list_series(session, org_id, holiday.series):
                same.series = None
    _audit(session, current_user, "holiday.changed", holiday, old=old, new=_snapshot(holiday))
    session.commit()
    return _schema(holiday)


def remove_holiday(session: Session, current_user: CurrentUser, holiday_id: uuid.UUID) -> None:
    """Only holidays the company added. One that repeats stops: it goes from that year on, and
    earlier years keep it."""
    holiday = _get_holiday(session, current_user, holiday_id)
    if calendar.kind(holiday.series):
        raise HolidayIsDefault
    day = holiday.holiday_date
    org_id = current_user.organization_id
    same = repository.list_series(session, org_id, holiday.series) if holiday.series else [holiday]
    for item in same:
        if item.holiday_date >= day:
            _audit(session, current_user, "holiday.removed", item, old=_snapshot(item))
            session.delete(item)
        else:
            item.series = None
    session.commit()
