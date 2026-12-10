import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.organizations.models import Organization, PublicHoliday


def get_organization(session: Session, organization_id: uuid.UUID) -> Organization | None:
    return session.get(Organization, organization_id)


def list_holidays(
    session: Session, organization_id: uuid.UUID, start: date, end: date
) -> list[PublicHoliday]:
    return list(
        session.scalars(
            select(PublicHoliday)
            .where(
                PublicHoliday.organization_id == organization_id,
                PublicHoliday.holiday_date.between(start, end),
            )
            .order_by(PublicHoliday.holiday_date)
        )
    )


def get_holiday(
    session: Session, organization_id: uuid.UUID, holiday_id: uuid.UUID
) -> PublicHoliday | None:
    return session.scalar(
        select(PublicHoliday).where(
            PublicHoliday.organization_id == organization_id, PublicHoliday.id == holiday_id
        )
    )


def list_series(
    session: Session, organization_id: uuid.UUID, series: str | None = None
) -> list[PublicHoliday]:
    """Holidays that come back every year, oldest first."""
    query = select(PublicHoliday).where(
        PublicHoliday.organization_id == organization_id, PublicHoliday.series.is_not(None)
    )
    if series is not None:
        query = query.where(PublicHoliday.series == series)
    return list(session.scalars(query.order_by(PublicHoliday.holiday_date)))


def add_missing_holidays(session: Session, rows: list[dict]) -> None:
    """Two requests may fill in the same year at once: the second one's rows are ignored."""
    session.execute(
        insert(PublicHoliday).on_conflict_do_nothing(
            constraint="uq_public_holiday_organization_id_series_date"
        ),
        rows,
    )
