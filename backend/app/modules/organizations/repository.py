import uuid
from datetime import date

from sqlalchemy import select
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


def get_holiday_on(session: Session, organization_id: uuid.UUID, day: date) -> PublicHoliday | None:
    return session.scalar(
        select(PublicHoliday).where(
            PublicHoliday.organization_id == organization_id, PublicHoliday.holiday_date == day
        )
    )
