"""RUK-51: HR prints the annual leave register."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from app.modules.leave.models import LeaveBalanceEntry
from tests.api.conftest import MON, as_


def register(client, year=2030, who="hr"):
    as_(client, who)
    return client.get("/leave/register", params={"year": year})


def at(day):
    return datetime(day.year, day.month, day.day, 12, tzinfo=UTC)


def test_br_leave_15_register_lists_annual_leave_by_start_date(client, org, leave):
    approved = {"kind": "annual", "decided_at": at(date(2030, 1, 10))}
    leave("Mehdi", MON + timedelta(days=7), status="APPROVED", **approved)
    leave("Fatima", MON, MON + timedelta(days=1), status="APPROVED", reason="Secret", **approved)
    leave("Rachid", MON + timedelta(days=9), status="CANCELLED", **approved)
    # None of these belong: another type, not decided, cancelled before approval, another year
    leave("Fatima", MON + timedelta(days=20), status="APPROVED", decided_at=at(MON))
    leave("Fatima", MON + timedelta(days=21), kind="annual")
    leave("Fatima", MON + timedelta(days=22), kind="annual", status="CANCELLED")
    leave("Fatima", date(2031, 1, 6), status="APPROVED", **approved)
    rows = register(client).json()["rows"]
    assert [(r["employee"], r["cancelled"]) for r in rows] == [
        ("Fatima Test", False),
        ("Mehdi Test", False),
        ("Rachid Test", True),
    ]
    assert rows[0] == {
        "employee": "Fatima Test",
        "department": "Opérations",
        "start_date": "2030-03-04",
        "end_date": "2030-03-05",
        "start_half": False,
        "end_half": False,
        "working_days": 2.0,
        "approved_on": "2030-01-10",
        "cancelled": False,
        "short_notice": False,
    }


@pytest.mark.parametrize(("days", "short"), [(30, False), (29, True)])
def test_br_leave_15_marks_leave_approved_less_than_30_days_before(client, org, leave, days, short):
    decided = at(MON - timedelta(days=days))
    leave("Fatima", status="APPROVED", kind="annual", decided_at=decided)
    (row,) = register(client).json()["rows"]
    assert row["short_notice"] is short


def test_br_leave_15_register_shows_days_carried_over(client, org, leave, engine):
    with Session(engine) as s, s.begin():
        for year in (2029, 2030):
            s.add(
                LeaveBalanceEntry(
                    organization_id=leave.organization_id,
                    employee_id=org["Fatima"],
                    leave_type_id=leave.types["annual"],
                    period=year,
                    kind="opening",
                    days=Decimal(10),
                )
            )
    leave("Fatima", date(2029, 6, 4), date(2029, 6, 6), status="APPROVED", kind="annual")
    assert register(client).json()["carried_over"] == [
        {"employee": "Fatima Test", "department": "Opérations", "days": 7.0}
    ]
    assert register(client, 2029).json()["carried_over"] == []


def test_register_of_an_empty_year(client, org, leave):
    assert register(client).json() == {"rows": [], "carried_over": []}


def test_br_gen_01_register_is_for_hr_of_the_same_organization(client, org, leave):
    leave("Outsider", status="APPROVED", kind="foreign", decided_at=at(MON))
    for who in ("employee", "manager", "admin", "finance"):
        assert register(client, who=who).status_code == 403
    assert register(client).json()["rows"] == []
    (row,) = register(client, who="outsider").json()["rows"]
    assert row["employee"] == "Outsider Test"
