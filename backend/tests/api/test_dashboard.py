"""RUK-48: the home dashboard filters people and leave on the backend, per role."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.employees.models import Department, Employee, RoleAssignment
from app.modules.leave.models import LeaveBalanceEntry, LeaveRequest, LeaveType
from app.modules.organizations.models import Organization
from tests.api.conftest import PASSWORD, login

MON = date(2030, 3, 4)
RANGE = {"from": MON.isoformat(), "to": (MON + timedelta(days=14)).isoformat()}


@pytest.fixture
def org(engine, provider):
    """Rachid manages Fatima and Mehdi (Opérations) and Salma (Finance): a team spanning two
    departments. Old is a deactivated report. Omar has no manager. Karim is HR, Nadia admin,
    Hamza finance. Other Co. is another organization with its own HR user."""
    ids = {}
    with Session(engine) as s, s.begin():

        def person(o, first, *, login=None, roles=(), dept=None, manager=None, status="active"):
            user = None
            if login:
                email = f"{login}@atlas.example"
                user = User(
                    organization_id=o.id,
                    email=email,
                    status="active",
                    auth_user_id=provider.add_user(email, PASSWORD),
                )
                s.add(user)
                s.flush()
                s.add_all(
                    RoleAssignment(organization_id=o.id, user_id=user.id, role=r)
                    for r in ("employee", *roles)
                )
            emp = Employee(
                organization_id=o.id,
                user_id=user.id if user else None,
                first_name=first,
                last_name="Test",
                job_title=f"Poste {first}",
                department_id=dept.id if dept else None,
                manager_id=ids[manager] if manager else None,
                hire_date=date(2020, 1, 1),
                status=status,
            )
            s.add(emp)
            s.flush()
            ids[first] = emp.id
            return emp

        atlas, other = Organization(name="Atlas"), Organization(name="Other Co")
        s.add_all([atlas, other])
        s.flush()
        ops = Department(organization_id=atlas.id, name="Opérations")
        fin = Department(organization_id=atlas.id, name="Finance")
        s.add_all([ops, fin])
        s.flush()
        ids["ops"], ids["fin"] = ops.id, fin.id

        person(atlas, "Rachid", login="manager", roles=("manager",), dept=ops)
        person(atlas, "Fatima", login="employee", dept=ops, manager="Rachid")
        person(atlas, "Mehdi", dept=ops, manager="Rachid")
        person(atlas, "Salma", dept=fin, manager="Rachid")
        person(atlas, "Old", dept=ops, manager="Rachid", status="deactivated")
        person(atlas, "Omar", login="omar")
        person(atlas, "Karim", login="hr", roles=("hr",))
        person(atlas, "Nadia", login="admin", roles=("admin",))
        person(atlas, "Hamza", login="finance", roles=("finance",), dept=fin)
        person(other, "Outsider", login="outsider", roles=("hr", "manager"))

        annual = LeaveType(organization_id=atlas.id, name="Congé annuel", uses_balance=True)
        unpaid = LeaveType(organization_id=atlas.id, name="Sans solde", uses_balance=False)
        foreign = LeaveType(organization_id=other.id, name="Secret", uses_balance=False)
        s.add_all([annual, unpaid, foreign])
        s.flush()
        s.add(
            LeaveBalanceEntry(
                organization_id=atlas.id,
                employee_id=ids["Mehdi"],
                leave_type_id=annual.id,
                period=2030,
                kind="opening",
                days=Decimal(10),
            )
        )

        def request(o, who, leave_type, start, end, status, approver=None):
            s.add(
                LeaveRequest(
                    organization_id=o.id,
                    employee_id=ids[who],
                    leave_type_id=leave_type.id,
                    start_date=start,
                    end_date=end,
                    working_days=Decimal((end - start).days + 1),
                    status=status,
                    approver_employee_id=ids[approver] if approver else None,
                )
            )

        request(atlas, "Mehdi", annual, MON, MON + timedelta(days=2), "APPROVED", "Rachid")
        request(atlas, "Mehdi", unpaid, MON + timedelta(days=7), MON + timedelta(7), "SUBMITTED")
        request(atlas, "Salma", unpaid, MON, MON, "SUBMITTED", "Rachid")
        request(atlas, "Fatima", annual, MON + timedelta(30), MON + timedelta(31), "APPROVED")
        today = date.today()
        request(atlas, "Fatima", unpaid, today, today, "APPROVED", "Rachid")
        request(other, "Outsider", foreign, MON, MON, "APPROVED")
    return ids


def get(client, who, path, **params):
    assert login(client, email=f"{who}@atlas.example").status_code == 204
    return client.get(path, params={**RANGE, **params})


def names(people):
    return [p["first_name"] for p in people]


# --- Employee view (AC 7-9) ---


def test_employee_sees_manager_and_team_with_approved_absences_only(client, org):
    response = get(client, "employee", "/dashboard/me")
    assert response.status_code == 200
    body = response.json()
    assert body["range"] == {"start": RANGE["from"], "end": RANGE["to"]}
    assert body["manager"]["first_name"] == "Rachid"
    assert sorted(names(body["team"])) == ["Mehdi", "Salma"]  # not me, not deactivated Old

    team = {p["first_name"]: p for p in body["team"]}
    assert team["Mehdi"]["status"] == "absent"
    assert [(p["status"], p["leave_type"]) for p in team["Mehdi"]["periods"]] == [("absent", None)]
    assert team["Salma"]["status"] == "present"  # her pending request is not for colleagues
    assert team["Salma"]["department"] == "Finance"
    assert team["Salma"]["job_title"] == "Poste Salma"


def test_employee_never_receives_leave_types_pending_requests_or_balances(client, org):
    raw = get(client, "employee", "/dashboard/me").text
    for leaked in ("Congé annuel", "Sans solde", "pending", "balances", "hire_date", "email"):
        assert leaked not in raw


def test_employee_without_manager_has_no_manager_and_no_team(client, org):
    body = get(client, "omar", "/dashboard/me").json()
    assert (body["manager"], body["team"]) == (None, [])


def test_default_range_is_today_and_the_next_14_days(client, org):
    login(client, email="employee@atlas.example")
    body = client.get("/dashboard/me").json()
    start = date.fromisoformat(body["range"]["start"])
    assert date.fromisoformat(body["range"]["end"]) - start == timedelta(days=14)


def test_an_invalid_range_is_refused(client, org):
    response = get(
        client, "employee", "/dashboard/me", **{"from": "2030-03-10", "to": "2030-03-01"}
    )
    assert response.json() == {"error": "invalid_dates"}


# --- Manager view (AC 10-12, 22) ---


def test_br_leave_05_manager_sees_direct_reports_with_types_pending_and_balances(client, org):
    body = get(client, "manager", "/dashboard/team").json()
    members = {m["first_name"]: m for m in body["members"]}
    assert sorted(members) == ["Fatima", "Mehdi", "Salma"]  # direct reports, active only

    mehdi = members["Mehdi"]
    assert mehdi["status"] == "absent"
    assert [(p["status"], p["leave_type"]) for p in mehdi["periods"]] == [
        ("absent", "Congé annuel"),
        ("pending", "Sans solde"),
    ]
    assert mehdi["balances"] == [{"leave_type": "Congé annuel", "available": 7.0}]
    assert members["Salma"]["status"] == "pending"
    assert body["pending_decisions"] == 1


def test_a_managers_team_can_span_two_departments(client, org):
    body = get(client, "manager", "/dashboard/team").json()
    departments = {m["first_name"]: m["department"] for m in body["members"]}
    assert departments == {"Fatima": "Opérations", "Mehdi": "Opérations", "Salma": "Finance"}


def test_only_managers_get_the_team_view(client, org):
    for who in ("employee", "finance", "admin"):
        response = get(client, who, "/dashboard/team")
        assert (response.status_code, response.json()) == (403, {"error": "forbidden"}), who


# --- HR and Admin view (AC 13-17) ---


def test_hr_sees_everyone_with_leave_types_pending_and_structure(client, org):
    body = get(client, "hr", "/dashboard/organization").json()
    people = {p["first_name"]: p for p in body["people"]}
    assert "Old" not in people  # deactivated hidden by default (BR-GEN-05)
    assert "Outsider" not in people
    assert people["Fatima"]["manager"] == "Rachid Test"
    assert people["Fatima"]["manager_id"] == str(org["Rachid"])
    assert people["Salma"]["status"] == "pending"
    assert {p["leave_type"] for p in people["Mehdi"]["periods"]} == {"Congé annuel", "Sans solde"}
    assert body["away_today"] == [
        {"department": None, "count": 0, "total": 3},  # Omar, Karim, Nadia
        {"department": "Finance", "count": 0, "total": 2},
        {"department": "Opérations", "count": 1, "total": 3},
    ]
    assert {d["name"] for d in body["departments"]} == {"Opérations", "Finance"}
    assert [m["name"] for m in body["managers"]] == ["Rachid Test"]


def test_hr_filters_by_department_manager_status_and_name(client, org):
    by_dept = get(client, "hr", "/dashboard/organization", department_id=str(org["fin"])).json()
    assert sorted(names(by_dept["people"])) == ["Hamza", "Salma"]

    by_manager = client.get(
        "/dashboard/organization", params={**RANGE, "manager_id": str(org["Rachid"])}
    ).json()
    assert sorted(names(by_manager["people"])) == ["Fatima", "Mehdi", "Salma"]

    with_old = client.get(
        "/dashboard/organization", params={**RANGE, "include_deactivated": "true"}
    ).json()
    old = next(p for p in with_old["people"] if p["first_name"] == "Old")
    assert old["active"] is False

    search = client.get("/dashboard/organization", params={**RANGE, "q": "fat"}).json()
    assert names(search["people"]) == ["Fatima"]


def test_admin_sees_people_and_structure_but_no_leave_types_balances_or_pending(client, org):
    response = get(client, "admin", "/dashboard/organization")
    assert response.status_code == 200
    people = {p["first_name"]: p for p in response.json()["people"]}
    assert people["Salma"]["status"] == "present"
    assert people["Mehdi"]["status"] == "absent"
    assert all(p["leave_type"] is None for person in people.values() for p in person["periods"])
    for leaked in ("Congé annuel", "Sans solde", "pending", "balances"):
        assert leaked not in response.text


def test_employees_managers_and_finance_cannot_open_the_organization_view(client, org):
    for who in ("employee", "manager", "finance"):
        assert get(client, who, "/dashboard/organization").status_code == 403, who


# --- BR-GEN-01 ---


def test_br_gen_01_no_view_returns_another_organizations_data(client, org):
    for path in ("/dashboard/me", "/dashboard/team", "/dashboard/organization"):
        response = get(client, "outsider", path)
        assert response.status_code == 200, path
        for leaked in ("Rachid", "Fatima", "Mehdi", "Salma", "Opérations", "Congé annuel"):
            assert leaked not in response.text, (path, leaked)
    org_view = get(client, "outsider", "/dashboard/organization").json()
    assert names(org_view["people"]) == ["Outsider"]
