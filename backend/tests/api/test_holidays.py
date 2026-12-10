"""RUK-28: the Moroccan calendar every company starts with, and what HR can change in it."""

from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.leave.models import LeaveRequest, LeaveType
from app.modules.organizations.service import holiday_dates
from tests.api.conftest import as_, audit_entries

PATH = "/organization/holidays"


def listed(client, year=2027) -> list[dict]:
    response = client.get(PATH, params={"year": year})
    assert response.status_code == 200
    return response.json()


def named(client, name, year=2027) -> dict:
    (holiday,) = [h for h in listed(client, year) if h["name"] == name]
    return holiday


def put(client, holiday, **over):
    fields = ("date", "name", "days", "yearly", "estimated")
    body = {k: holiday[k] for k in fields} | over
    return client.put(f"{PATH}/{holiday['id']}", json=body)


def add(client, **over):
    body = {"date": "2027-12-25", "name": "Noël", "yearly": True, **over}
    response = client.post(PATH, json=body)
    assert response.status_code == 201, response.json()
    return response.json()


def days_off(engine, start, end) -> set[date]:
    with Session(engine) as s:
        org_id = s.scalar(select(User.organization_id).where(User.email == "hr@atlas.example"))
        return holiday_dates(s, org_id, start, end)


# --- The default calendar ---


def test_every_company_starts_with_the_moroccan_holidays(client, org):
    as_(client, "hr")
    holidays = listed(client)
    assert len(holidays) == 15
    assert [h["date"] for h in holidays] == sorted(h["date"] for h in holidays)
    fitr = named(client, "Aïd al-Fitr")
    assert (fitr["kind"], fitr["days"], fitr["estimated"]) == ("religious", 2, True)
    throne = named(client, "Fête du Trône")
    assert (throne["kind"], throne["date"], throne["days"]) == ("fixed", "2027-07-30", 1)
    assert listed(client) == holidays  # filled in once


def test_br_leave_01_default_holidays_count_without_anyone_opening_the_calendar(org, engine):
    assert days_off(engine, date(2027, 3, 8), date(2027, 3, 12)) == {
        date(2027, 3, 10),
        date(2027, 3, 11),
    }


def test_a_year_without_known_religious_dates_still_has_the_fixed_holidays(client, org):
    assert {h["kind"] for h in listed(as_(client, "hr"), 2040)} == {"fixed"}


# --- The number of days is the company's choice ---


@pytest.mark.parametrize(
    ("days", "expected"),
    [(0, set()), (1, {10}), (3, {10, 11, 12})],
)
def test_br_leave_01_the_company_sets_how_many_days_a_holiday_lasts(
    client, org, engine, days, expected
):
    as_(client, "hr")
    assert put(client, named(client, "Aïd al-Fitr"), days=days).status_code == 200
    off = days_off(engine, date(2027, 3, 1), date(2027, 3, 31))
    assert {d.day for d in off} == expected


def test_a_holiday_that_started_before_the_period_still_counts(client, org, engine):
    as_(client, "hr")
    add(client, date="2027-12-31", name="Pont", days=3, yearly=False)
    off = days_off(engine, date(2028, 1, 2), date(2028, 1, 3))
    assert off == {date(2028, 1, 2)}


@pytest.mark.parametrize("seen_first", [False, True])
def test_the_number_of_days_carries_over_to_the_following_years(client, org, seen_first):
    as_(client, "hr")
    if seen_first:
        listed(client, 2028)
    put(client, named(client, "Fête du Trône"), days=0)
    assert named(client, "Fête du Trône", 2028)["days"] == 0
    assert named(client, "Fête du Trône", 2026)["days"] == 1


@pytest.mark.parametrize("days", [-1, 6])
def test_an_unreasonable_number_of_days_is_refused(client, org, days):
    as_(client, "hr")
    assert put(client, named(client, "Aïd al-Fitr"), days=days).status_code == 422


# --- Religious dates are estimates until HR confirms them ---


def test_hr_corrects_and_confirms_a_religious_date(client, org, engine):
    as_(client, "hr")
    put(client, named(client, "Aïd al-Fitr"), date="2027-03-11", estimated=False)
    fitr = named(client, "Aïd al-Fitr")  # still once: the default is not added again
    assert (fitr["date"], fitr["estimated"]) == ("2027-03-11", False)
    assert days_off(engine, date(2027, 3, 1), date(2027, 3, 31)) == {
        date(2027, 3, 11),
        date(2027, 3, 12),
    }


def test_a_religious_date_can_fall_on_another_holiday(client, org):
    as_(client, "hr")
    assert put(client, named(client, "Aïd al-Mawlid"), date="2027-08-14").status_code == 200
    assert len(listed(client)) == 15


def test_a_default_holiday_keeps_its_name_and_its_year(client, org):
    as_(client, "hr")
    fitr = named(client, "Aïd al-Fitr")
    assert put(client, fitr, name="Autre").json()["name"] == "Aïd al-Fitr"
    assert put(client, fitr, date="2028-03-10").json() == {"error": "holiday_year"}


def test_a_default_holiday_is_set_to_zero_days_rather_than_removed(client, org):
    as_(client, "hr")
    response = client.delete(f"{PATH}/{named(client, 'Aïd al-Fitr')['id']}")
    assert (response.status_code, response.json()) == (409, {"error": "holiday_is_default"})


# --- The company's own holidays ---


def test_a_yearly_holiday_comes_back_every_year(client, org):
    as_(client, "hr")
    add(client, days=2)
    later = named(client, "Noël", 2030)
    assert (later["date"], later["days"], later["kind"]) == ("2030-12-25", 2, None)
    assert "Noël" not in [h["name"] for h in listed(client, 2026)]


def test_a_one_off_holiday_does_not_come_back(client, org):
    as_(client, "hr")
    add(client, yearly=False)
    assert "Noël" not in [h["name"] for h in listed(client, 2028)]


def test_29_february_only_comes_back_in_leap_years(client, org):
    as_(client, "hr")
    add(client, date="2028-02-29", name="Bissextile")
    assert "Bissextile" not in [h["name"] for h in listed(client, 2029)]
    assert named(client, "Bissextile", 2032)["date"] == "2032-02-29"


def test_removing_a_yearly_holiday_stops_it_and_keeps_the_past(client, org, engine):
    as_(client, "hr")
    add(client)
    listed(client, 2029)
    client.delete(f"{PATH}/{named(client, 'Noël', 2028)['id']}")
    for year in (2028, 2029, 2030):
        assert "Noël" not in [h["name"] for h in listed(client, year)]
    assert named(client, "Noël", 2027)["yearly"] is False
    assert len(audit_entries(engine, "holiday.removed")) == 2


def test_a_holiday_can_start_or_stop_repeating(client, org):
    as_(client, "hr")
    add(client, yearly=False)
    assert put(client, named(client, "Noël"), yearly=True).json()["yearly"] is True
    named(client, "Noël", 2028)
    put(client, named(client, "Noël"), yearly=False)
    for year in (2028, 2029):
        assert "Noël" not in [h["name"] for h in listed(client, year)]


def test_a_change_reaches_later_years_whether_or_not_they_were_opened(client, org):
    as_(client, "hr")
    add(client)
    named(client, "Noël", 2028)
    put(client, named(client, "Noël"), date="2027-12-24", name="Réveillon", days=2)
    for year in (2028, 2029):
        later = named(client, "Réveillon", year)
        assert (later["date"], later["days"]) == (f"{year}-12-24", 2)
        assert "Noël" not in [h["name"] for h in listed(client, year)]


def test_a_company_holiday_can_change_after_a_religious_date_moved_onto_it(client, org):
    as_(client, "hr")
    ours = add(client, date="2027-08-17", name="Pont", yearly=False)
    put(client, named(client, "Aïd al-Mawlid"), date="2027-08-17")
    assert put(client, ours, days=2).status_code == 200


@pytest.mark.parametrize("start, end", [("0001-01-01", "0001-01-02"), ("2027-01-01", "9999-12-31")])
def test_absurd_request_dates_do_not_fill_in_thousands_of_years(client, org, engine, start, end):
    with Session(engine) as s, s.begin():
        org_id = s.scalar(select(User.organization_id).where(User.email == "hr@atlas.example"))
        leave_type = LeaveType(organization_id=org_id, name="Congé", uses_balance=False)
        s.add(leave_type)
        s.flush()
        type_id = str(leave_type.id)
    body = {"leave_type_id": type_id, "start_date": start, "end_date": end}
    response = as_(client, "employee").post("/leave/requests/preview", json=body)
    assert response.json() == {"error": "invalid_dates"}


def test_two_company_holidays_on_one_date_are_refused(client, org):
    as_(client, "hr")
    add(client)
    again = client.post(PATH, json={"date": "2027-12-25", "name": "Encore"})
    assert (again.status_code, again.json()) == (409, {"error": "holiday_exists"})


def test_a_blank_name_is_refused(client, org):
    response = as_(client, "hr").post(PATH, json={"date": "2027-12-25", "name": "   "})
    assert response.status_code == 422


# --- Permissions, isolation, audit, and what is already decided ---


def test_hr_and_admin_only_can_change_the_calendar(client, org):
    for who in ("employee", "manager", "finance"):
        as_(client, who)
        holiday = named(client, "Aïd al-Fitr")  # everyone can read it
        assert put(client, holiday, days=1).status_code == 403
        assert client.delete(f"{PATH}/{holiday['id']}").status_code == 403
        assert client.put(
            "/organization/rest-days", json={"weekly_rest_days": [7]}
        ).status_code == (403)
    as_(client, "admin")
    assert put(client, named(client, "Aïd al-Fitr"), days=1).status_code == 200


def test_br_gen_01_each_company_has_its_own_calendar(client, org):
    as_(client, "hr")
    ours = add(client)
    put(client, named(client, "Aïd al-Fitr"), days=0)

    as_(client, "outsider")
    assert named(client, "Aïd al-Fitr")["days"] == 2
    assert "Noël" not in [h["name"] for h in listed(client)]
    assert put(client, ours, name="Volé").status_code == 404
    assert client.delete(f"{PATH}/{ours['id']}").status_code == 404


def test_br_gen_02_every_change_is_audited(client, org, engine):
    as_(client, "hr")
    put(client, named(client, "Aïd al-Fitr"), days=3)
    (changed,) = audit_entries(engine, "holiday.changed")
    assert (changed.old_value["days"], changed.new_value["days"]) == (2, 3)

    christmas = add(client, yearly=False)
    client.delete(f"{PATH}/{christmas['id']}")
    (removed,) = audit_entries(engine, "holiday.removed")
    assert removed.old_value["name"] == "Noël"


def test_approved_requests_are_not_recalculated(client, org, engine):
    with Session(engine) as s, s.begin():
        org_id = s.scalar(select(User.organization_id).where(User.email == "hr@atlas.example"))
        leave_type = LeaveType(organization_id=org_id, name="Congé", uses_balance=False)
        s.add(leave_type)
        s.flush()
        s.add(
            LeaveRequest(
                organization_id=org_id,
                employee_id=org["Fatima"],
                leave_type_id=leave_type.id,
                start_date=date(2027, 3, 8),
                end_date=date(2027, 3, 12),
                working_days=3,
                status="APPROVED",
            )
        )
    as_(client, "hr")
    put(client, named(client, "Aïd al-Fitr"), days=0)
    with Session(engine) as s:
        assert s.scalar(select(LeaveRequest.working_days)) == 3
