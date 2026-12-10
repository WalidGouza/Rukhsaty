"""RUK-30 to RUK-34: opening balances, monthly accrual, carry-over and manual adjustments."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.employees.models import Employee
from app.modules.leave.models import LeaveBalanceEntry, LeaveRequest, LeaveType
from app.modules.organizations import service as organizations
from app.modules.organizations.models import Organization
from scripts import accrue as accrue_script
from tests.api.conftest import as_, audit_entries

TODAY = date(2030, 12, 10)


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    monkeypatch.setattr(organizations, "today", lambda session, org_id: TODAY)


@pytest.fixture
def annual(org, engine):
    """Atlas's annual leave: 1.5 days a month, 5 days of carry-over before HR is alerted."""
    with Session(engine) as s, s.begin():
        org_id = s.scalar(select(Employee.organization_id).where(Employee.id == org["Fatima"]))
        leave_type = LeaveType(
            organization_id=org_id,
            name="Congé annuel",
            uses_balance=True,
            is_annual=True,
            accrual_days_per_month=Decimal("1.5"),
            carry_over_limit=Decimal(5),
        )
        s.add(leave_type)
        s.flush()
        return leave_type.id


@pytest.fixture
def ledger(org, annual, engine):
    def _add(days, period=2030, kind="opening", who="Fatima"):
        with Session(engine) as s, s.begin():
            employee = s.get_one(Employee, org[who])
            s.add(
                LeaveBalanceEntry(
                    organization_id=employee.organization_id,
                    employee_id=employee.id,
                    leave_type_id=annual,
                    period=period,
                    kind=kind,
                    days=Decimal(str(days)),
                )
            )

    return _add


@pytest.fixture
def taken(org, annual, engine):
    """Leave already approved, straight in the database: the past can't be requested."""

    def _add(days, start, who="Fatima"):
        with Session(engine) as s, s.begin():
            employee = s.get_one(Employee, org[who])
            s.add(
                LeaveRequest(
                    organization_id=employee.organization_id,
                    employee_id=employee.id,
                    leave_type_id=annual,
                    start_date=start,
                    end_date=start,
                    working_days=Decimal(days),
                    status="APPROVED",
                )
            )

    return _add


def balance(client, year=2030, **params):
    (found,) = client.get("/leave/balances", params={"year": year, **params}).json()
    return found


def submit(client, annual, start, end):
    body = {"leave_type_id": str(annual), "start_date": start, "end_date": end}
    draft = client.post("/leave/requests", json=body).json()
    return client.post(f"/leave/requests/{draft['id']}/submit")


def accrue(client, month="2030-11"):
    return client.post("/leave/accruals", json={"month": month})


def adjust(client, org, annual, days, reason="Erreur de saisie", who="Fatima"):
    body = {
        "employee_id": str(org[who]),
        "leave_type_id": str(annual),
        "days": days,
        "reason": reason,
    }
    return client.post("/leave/balances/adjustments", json=body)


def entries(engine, employee_id):
    with Session(engine) as s:
        query = select(LeaveBalanceEntry).where(LeaveBalanceEntry.employee_id == employee_id)
        return {e.kind: float(e.days) for e in s.scalars(query)}


def change(engine, model, row_id, **values):
    with Session(engine) as s, s.begin():
        row = s.get_one(model, row_id)
        for key, value in values.items():
            setattr(row, key, value)


# --- RUK-30: opening balance ---


def test_opening_balance_is_audited(client, org, annual, engine):
    as_(client, "hr")
    body = {
        "employee_id": str(org["Fatima"]),
        "leave_type_id": str(annual),
        "period": 2030,
        "days": 8,
    }
    path = "/leave/balances/opening"
    assert client.post(path, json=body).json()["available"] == 8
    assert client.post(path, json={**body, "days": 6}).json()["available"] == 6
    audited = audit_entries(engine, "balance.opening_set")
    assert [a.new_value["employee_id"] for a in audited] == [str(org["Fatima"])] * 2


# --- RUK-33: the balance runs on (BR-LEAVE-07) ---


def test_br_leave_07_all_unused_days_carry_over_to_the_next_year(client, ledger, taken):
    ledger(18, 2029)
    taken(6, date(2029, 8, 1))
    ledger(10, 2030)
    as_(client, "employee")
    now = balance(client)
    assert (now["carried_over"], now["opening"], now["available"]) == (12, 10, 22)
    assert balance(client, 2031)["carried_over"] == 22
    assert balance(client, 2029)["available"] == 12


def test_br_leave_07_days_left_in_december_can_be_used_in_january(client, annual, ledger):
    ledger(3)
    as_(client, "employee")
    assert submit(client, annual, "2031-01-06", "2031-01-08").status_code == 200
    assert balance(client, 2031)["available"] == 0


def test_br_leave_05_days_reserved_for_next_year_cannot_be_spent_twice(client, annual, ledger):
    ledger(3)
    as_(client, "employee")
    assert submit(client, annual, "2031-01-06", "2031-01-07").status_code == 200
    now = balance(client)
    assert (now["reserved_later"], now["available"]) == (2, 1)
    refused = submit(client, annual, "2030-12-16", "2030-12-17")
    assert refused.json() == {"error": "insufficient_balance"}
    assert submit(client, annual, "2030-12-16", "2030-12-16").status_code == 200


def test_br_leave_07_hr_sees_old_days_and_days_above_the_limit(client, ledger, taken):
    ledger(10, 2028)
    ledger(12, 2029)
    taken(4, date(2029, 8, 1))  # the oldest days go first: 6 of 2028 are left
    ledger(20, 2029, who="Mehdi")  # nothing old, but 20 carried over for a limit of 5
    ledger(18, 2030, who="Rachid")  # earned this year
    ledger(18, 2028, who="Old")  # deactivated
    rows = as_(client, "hr").get("/leave/balances/old").json()
    assert [(r["employee"], r["old_days"], r["carried_over"]) for r in rows] == [
        ("Fatima Test", 6, 18),
        ("Mehdi Test", 0, 20),
    ]
    assert rows[0]["carry_over_limit"] == 5


def test_br_leave_07_removing_old_days_clears_the_list(client, org, annual, ledger):
    ledger(6, 2028)
    as_(client, "hr")
    assert len(client.get("/leave/balances/old").json()) == 1
    adjust(client, org, annual, -6)
    assert client.get("/leave/balances/old").json() == []


def test_no_limit_means_no_alert_for_recent_days(client, annual, ledger, engine):
    change(engine, LeaveType, annual, carry_over_limit=None)
    ledger(20, 2029)
    assert as_(client, "hr").get("/leave/balances/old").json() == []


# --- RUK-34: manual adjustment (BR-LEAVE-13) ---


def test_br_leave_13_hr_adjusts_a_balance_with_a_reason(client, org, annual, ledger, engine):
    ledger(10)
    as_(client, "hr")
    assert adjust(client, org, annual, 2.5).json()["available"] == 12.5
    assert adjust(client, org, annual, -20).json()["available"] == -7.5  # may go below zero

    as_(client, "employee")
    seen = balance(client)["entries"]
    assert [(e["kind"], e["days"], e["reason"]) for e in seen[1:]] == [
        ("adjustment", 2.5, "Erreur de saisie"),
        ("adjustment", -20, "Erreur de saisie"),
    ]
    audited = audit_entries(engine, "balance.adjusted")
    assert [a.new_value["reason"] for a in audited] == ["Erreur de saisie"] * 2


@pytest.mark.parametrize(
    ("days", "reason"), [(1, " "), (0, "x"), (0.25, "x"), (400, "x"), (-400, "x")]
)
def test_br_leave_13_an_adjustment_needs_a_reason_and_valid_days(client, org, annual, days, reason):
    as_(client, "hr")
    assert adjust(client, org, annual, days, reason).status_code == 422


def test_a_type_without_balance_cannot_be_adjusted(client, org, annual, engine):
    change(engine, LeaveType, annual, uses_balance=False, is_annual=False)
    as_(client, "hr")
    assert adjust(client, org, annual, 1).json() == {"error": "leave_type_has_no_balance"}


# --- RUK-32: monthly accrual (BR-LEAVE-06) ---


def test_br_leave_06_each_active_employee_gets_the_monthly_days_once(client, org, annual, engine):
    as_(client, "hr")
    assert accrue(client).json() == {"added": 6}  # everyone in Atlas but Old
    assert accrue(client).json() == {"added": 0}
    assert entries(engine, org["Fatima"]) == {"accrual": 1.5}
    assert balance(client, employee_id=org["Fatima"])["accrued"] == 1.5
    assert accrue(client, "2030-10").json() == {"added": 6}


def test_br_gen_05_deactivated_employees_do_not_accrue(client, org, annual, engine):
    as_(client, "hr")
    accrue(client)
    assert entries(engine, org["Old"]) == {}


@pytest.mark.parametrize(
    ("hired", "expected"),
    [(date(2030, 11, 30), {"accrual": 1.5}), (date(2030, 12, 1), {})],
)
def test_br_leave_06_the_month_of_hire_counts_in_full(client, org, annual, engine, hired, expected):
    change(engine, Employee, org["Fatima"], hire_date=hired)
    as_(client, "hr")
    accrue(client)
    assert entries(engine, org["Fatima"]) == expected


@pytest.mark.parametrize(
    ("hired", "rate", "seniority"),
    [
        (date(2025, 11, 20), 1.5, 1.5),  # 5 years
        (date(2026, 11, 20), 1.5, None),  # 4 years
        (date(2025, 10, 20), 1.5, None),  # 5 years, another month
        (date(2019, 11, 1), 1.5, 3),  # 11 years
        (date(1985, 11, 1), 1.5, 12),  # 45 years: 13.5, but 18 + 12 = 30
        (date(2000, 11, 1), 2, 6),  # 30 years: 9, but 24 + 6 = 30
        (date(2000, 11, 1), 3, None),  # 36 a year already
    ],
)
def test_br_leave_06_seniority_adds_days_up_to_thirty_a_year(
    client, org, annual, engine, hired, rate, seniority
):
    change(engine, Employee, org["Fatima"], hire_date=hired)
    change(engine, LeaveType, annual, accrual_days_per_month=Decimal(str(rate)))
    as_(client, "hr")
    accrue(client)
    accrue(client)
    assert entries(engine, org["Fatima"]) == {
        "accrual": rate,
        **({"seniority": seniority} if seniority else {}),
    }


def test_br_leave_06_seniority_is_for_annual_leave_only(client, org, annual, engine):
    change(engine, Employee, org["Fatima"], hire_date=date(2010, 11, 1))
    change(engine, LeaveType, annual, is_annual=False)
    as_(client, "hr")
    accrue(client)
    assert entries(engine, org["Fatima"]) == {"accrual": 1.5}


@pytest.mark.parametrize(
    "setting",
    [{"accrual_days_per_month": None}, {"accrual_days_per_month": 0}, {"archived": True}],
)
def test_types_without_monthly_days_or_archived_do_not_accrue(client, annual, engine, setting):
    change(engine, LeaveType, annual, **setting)
    as_(client, "hr")
    assert accrue(client).json() == {"added": 0}


@pytest.mark.parametrize("month", ["2030-12", "2031-01"])
def test_a_month_accrues_only_once_it_is_over(client, annual, month):
    as_(client, "hr")
    assert accrue(client, month).json() == {"error": "month_not_over"}


@pytest.mark.parametrize("month", ["2030-13", "2030", "x", "0001-01"])
def test_an_invalid_month_is_refused(client, annual, month):
    as_(client, "hr")
    assert accrue(client, month).status_code == 422


def test_br_leave_06_monthly_days_must_be_whole_or_half(client, org, annual, engine):
    as_(client, "hr")
    body = {"name": "Autre", "uses_balance": True, "accrual_days_per_month": 1.25}
    assert client.post("/leave/types", json=body).status_code == 422
    # A rate saved before this rule stops the job instead of being silently rounded
    change(engine, LeaveType, annual, accrual_days_per_month=Decimal("1.25"))
    assert accrue(client).json() == {"error": "accrual_rate_not_half_day"}
    assert entries(engine, org["Fatima"]) == {}


def test_br_gen_02_accrued_days_are_audited(client, annual, engine):
    as_(client, "hr")
    accrue(client)
    audited = audit_entries(engine, "balance.accrued")
    assert len(audited) == 6
    with Session(engine) as s:
        hr = s.scalar(select(User.id).where(User.email == "hr@atlas.example"))
    assert {a.actor_user_id for a in audited} == {hr}


def test_the_monthly_command_accrues_every_organization(org, annual, engine):
    with Session(engine) as s, s.begin():
        other = s.scalar(select(Organization).where(Organization.name == "Other Co"))
        s.add(
            LeaveType(
                organization_id=other.id,
                name="Congé annuel",
                uses_balance=True,
                accrual_days_per_month=Decimal(2),
            )
        )
    # One organization's bad setting must not stop the others
    change(engine, LeaveType, annual, accrual_days_per_month=Decimal("1.25"))
    assert accrue_script.run(engine) is False
    assert entries(engine, org["Outsider"]) == {"accrual": 2}
    change(engine, LeaveType, annual, accrual_days_per_month=Decimal("1.5"))
    assert accrue_script.run(engine, date(2030, 11, 1)) is True
    assert entries(engine, org["Fatima"]) == {"accrual": 1.5}
    assert entries(engine, org["Outsider"]) == {"accrual": 2}
    assert {a.actor_user_id for a in audit_entries(engine, "balance.accrued")} == {None}


# --- Which type is annual leave ---


def test_only_one_balance_type_can_be_annual_leave(client, annual):
    as_(client, "hr")
    body = {"name": "Autre", "uses_balance": True, "is_annual": True}
    refused = client.post("/leave/types", json=body)
    assert (refused.status_code, refused.json()) == (409, {"error": "annual_type_exists"})
    assert client.post("/leave/types", json={**body, "uses_balance": False}).status_code == 422
    client.post(f"/leave/types/{annual}/archive")
    assert client.post("/leave/types", json=body).json()["is_annual"] is True


# --- Permissions and isolation ---


def test_only_hr_changes_balances(client, org, annual):
    for who in ("employee", "manager", "finance", "admin"):
        as_(client, who)
        assert adjust(client, org, annual, 1).status_code == 403
        assert accrue(client).status_code == 403
        assert client.get("/leave/balances/old").status_code == 403


def test_br_gen_01_balances_stay_inside_their_organization(client, org, annual, ledger, engine):
    ledger(18, 2028)
    as_(client, "outsider")
    assert adjust(client, org, annual, 1).json() == {"error": "employee_not_found"}
    assert adjust(client, org, annual, 1, who="Outsider").status_code == 404
    assert accrue(client).json() == {"added": 0}
    assert client.get("/leave/balances/old").json() == []
    assert entries(engine, org["Fatima"]) == {"opening": 18}
