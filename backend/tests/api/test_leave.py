"""Core leave loop through the real API: RUK-28/29/30/31/35/36/37/38/39/45."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from app.modules.auth.models import User
from app.modules.employees.models import Department, Employee, RoleAssignment
from app.modules.leave.models import LeaveBalanceEntry, LeaveType
from app.modules.organizations.models import Organization
from tests.api.conftest import PASSWORD, login

YEAR = 2030
MON = date(YEAR, 3, 4)  # Monday


def d(offset: int) -> str:
    return (MON + timedelta(days=offset)).isoformat()


@pytest.fixture
def world(engine, provider):
    """Atlas: Rachid (manager) manages Fatima; Mehdi is Fatima's colleague without a login;
    Omar has no manager; Karim is HR. Other Co. is another organization."""
    ids = {}
    with Session(engine) as s, s.begin():

        def person(org, first, *, login=None, roles=(), dept=None, manager=None):
            user = None
            if login:
                user = User(
                    organization_id=org.id,
                    email=f"{login}@atlas.example",
                    status="active",
                    auth_user_id=provider.add_user(f"{login}@atlas.example", PASSWORD),
                )
                s.add(user)
                s.flush()
                s.add_all(
                    RoleAssignment(organization_id=org.id, user_id=user.id, role=r)
                    for r in ("employee", *roles)
                )
            emp = Employee(
                organization_id=org.id,
                user_id=user.id if user else None,
                first_name=first,
                last_name="Test",
                department_id=dept.id if dept else None,
                manager_id=manager.id if manager else None,
                hire_date=date(2020, 1, 1),
                status="active",
            )
            s.add(emp)
            s.flush()
            ids[first] = emp.id
            return emp

        org = Organization(name="Atlas")
        other = Organization(name="Other Co")
        s.add_all([org, other])
        s.flush()
        ops = Department(organization_id=org.id, name="Opérations")
        s.add(ops)
        s.flush()
        rachid = person(org, "Rachid", login="manager", roles=("manager",), dept=ops)
        fatima = person(org, "Fatima", login="employee", dept=ops, manager=rachid)
        person(org, "Mehdi", dept=ops, manager=rachid)
        person(org, "Omar", login="omar")
        person(org, "Karim", login="hr", roles=("hr",))
        person(other, "Outsider", login="outsider", roles=("hr",))

        types = {
            "annual": LeaveType(organization_id=org.id, name="Congé annuel", uses_balance=True),
            "sick": LeaveType(
                organization_id=org.id,
                name="Maladie",
                uses_balance=False,
                backdating_limit_days=3,
            ),
            "unpaid": LeaveType(organization_id=org.id, name="Sans solde", uses_balance=False),
            "wedding": LeaveType(
                organization_id=org.id,
                name="Mariage",
                uses_balance=False,
                half_days_allowed=False,
                fixed_days_per_event=Decimal(4),
            ),
        }
        s.add_all(types.values())
        s.flush()
        ids.update({k: v.id for k, v in types.items()})
        for who in ("Fatima", "Omar", "Karim", "Rachid"):
            s.add(
                LeaveBalanceEntry(
                    organization_id=org.id,
                    employee_id=ids[who],
                    leave_type_id=types["annual"].id,
                    period=YEAR,
                    kind="opening",
                    days=Decimal(10),
                )
            )
        ids["fatima"] = fatima.id
    return ids


def as_(client, who):
    assert login(client, email=f"{who}@atlas.example").status_code == 204
    return client


def body(world, start, end, kind="annual", **extra):
    return {"leave_type_id": str(world[kind]), "start_date": start, "end_date": end, **extra}


def submitted(client, world, who, start, end, kind="annual", **extra):
    as_(client, who)
    draft = client.post("/leave/requests", json=body(world, start, end, kind, **extra))
    assert draft.status_code == 201, draft.json()
    response = client.post(f"/leave/requests/{draft.json()['id']}/submit")
    assert response.status_code == 200, response.json()
    return response.json()


def annual_balance(client, **params):
    balances = client.get("/leave/balances", params={"year": YEAR, **params}).json()
    return next(b for b in balances if b["leave_type"] == "Congé annuel")


def audit_actions(engine, entity_id):
    with Session(engine) as s:
        return s.scalars(
            select(AuditLog.action).where(AuditLog.entity_id == entity_id).order_by(AuditLog.id)
        ).all()


# --- RUK-28: rest days and public holidays ---


def test_br_leave_01_preview_excludes_rest_days_and_holidays(client, world, engine):
    as_(client, "hr")
    added = client.post("/organization/holidays", json={"date": d(2), "name": "Fête test"})
    assert added.status_code == 201
    assert audit_actions(engine, added.json()["id"]) == ["holiday.added"]

    as_(client, "employee")
    preview = client.post("/leave/requests/preview", json=body(world, d(0), d(13)))
    assert preview.json() == {"working_days": 9.0}  # 10 working days minus the holiday


def test_hr_sets_rest_days_and_it_is_audited(client, world, engine):
    as_(client, "hr")
    assert client.put("/organization/rest-days", json={"weekly_rest_days": [7]}).json() == {
        "weekly_rest_days": [7]
    }
    as_(client, "employee")
    assert client.post("/leave/requests/preview", json=body(world, d(0), d(6))).json() == {
        "working_days": 6.0
    }
    with Session(engine) as s:
        assert s.scalar(select(AuditLog.action)) == "organization.rest_days_changed"


def test_holidays_can_be_edited_and_removed_by_hr_only(client, world):
    as_(client, "employee")
    assert (
        client.post("/organization/holidays", json={"date": d(2), "name": "X"}).status_code == 403
    )
    as_(client, "hr")
    holiday = client.post("/organization/holidays", json={"date": d(2), "name": "X"}).json()
    changed = client.put(
        f"/organization/holidays/{holiday['id']}", json={"date": d(3), "name": "Y"}
    )
    assert changed.json()["date"] == d(3)
    assert client.delete(f"/organization/holidays/{holiday['id']}").status_code == 204
    left = client.get("/organization/holidays", params={"year": YEAR}).json()
    assert holiday["id"] not in [h["id"] for h in left]


def test_changed_holidays_do_not_recalculate_submitted_requests(client, world):
    request = submitted(client, world, "employee", d(0), d(4))
    as_(client, "hr")
    client.post("/organization/holidays", json={"date": d(2), "name": "Ajouté après"})
    as_(client, "employee")
    mine = client.get("/leave/requests").json()
    assert [r["working_days"] for r in mine if r["id"] == request["id"]] == [5.0]


# --- RUK-29: leave types ---


def test_hr_creates_and_archives_leave_types_with_audit(client, world, engine):
    as_(client, "employee")
    new = {"name": "Formation", "uses_balance": False}
    assert client.post("/leave/types", json=new).status_code == 403

    as_(client, "hr")
    created = client.post("/leave/types", json=new)
    assert created.status_code == 201
    assert client.post("/leave/types", json=new).json() == {"error": "leave_type_exists"}
    type_id = created.json()["id"]
    assert client.post(f"/leave/types/{type_id}/archive").json()["archived"] is True
    assert audit_actions(engine, created.json()["id"]) == [
        "leave_type.created",
        "leave_type.archived",
    ]

    as_(client, "employee")
    assert type_id not in [t["id"] for t in client.get("/leave/types").json()]
    archived = client.post(
        "/leave/requests", json={**body(world, d(0), d(1)), "leave_type_id": type_id}
    )
    assert archived.json() == {"error": "leave_type_archived"}


def test_br_leave_02_half_days_only_where_the_type_allows_them(client, world):
    as_(client, "employee")
    half = client.post("/leave/requests/preview", json=body(world, d(0), d(1), start_half=True))
    assert half.json() == {"working_days": 1.5}
    refused = client.post(
        "/leave/requests/preview", json=body(world, d(0), d(1), "wedding", start_half=True)
    )
    assert refused.json() == {"error": "half_day_not_allowed"}


def test_br_leave_10_exceptional_leave_has_fixed_days_per_event(client, world):
    as_(client, "employee")
    ok = client.post("/leave/requests/preview", json=body(world, d(0), d(3), "wedding"))
    assert ok.json() == {"working_days": 4.0}
    too_long = client.post("/leave/requests/preview", json=body(world, d(0), d(4), "wedding"))
    assert too_long.json() == {"error": "exceeds_fixed_days"}


# --- RUK-35: create and submit ---


def test_drafts_can_be_edited_and_deleted_but_submitted_requests_cannot(client, world):
    as_(client, "employee")
    draft = client.post("/leave/requests", json=body(world, d(0), d(1))).json()
    assert draft["status"] == "DRAFT"
    assert draft["working_days"] == 2.0
    edited = client.put(f"/leave/requests/{draft['id']}", json=body(world, d(0), d(4))).json()
    assert edited["working_days"] == 5.0
    assert client.delete(f"/leave/requests/{draft['id']}").status_code == 204

    request = submitted(client, world, "employee", d(7), d(8))
    assert client.delete(f"/leave/requests/{request['id']}").json() == {"error": "not_a_draft"}


def test_br_leave_05_submitting_reserves_the_days(client, world, engine):
    request = submitted(client, world, "employee", d(0), d(4))
    assert request["status"] == "SUBMITTED"
    balance = annual_balance(client)
    assert (balance["pending"], balance["available"]) == (5.0, 5.0)
    assert audit_actions(engine, request["id"]) == ["leave_request.submit"]


def test_br_leave_04_insufficient_balance_is_refused(client, world):
    as_(client, "employee")
    draft = client.post("/leave/requests", json=body(world, d(0), d(14))).json()  # 11 days
    assert client.post(f"/leave/requests/{draft['id']}/submit").json() == {
        "error": "insufficient_balance"
    }


def test_br_leave_04_unpaid_leave_has_no_balance_limit(client, world):
    request = submitted(client, world, "employee", d(0), d(14), "unpaid")
    assert request["status"] == "SUBMITTED"


def test_br_leave_05_pending_days_cannot_be_requested_twice(client, world):
    submitted(client, world, "employee", d(0), d(6))  # 5 days
    as_(client, "employee")
    draft = client.post("/leave/requests", json=body(world, d(14), d(20))).json()  # 5 more: ok
    assert client.post(f"/leave/requests/{draft['id']}/submit").status_code == 200
    third = client.post("/leave/requests", json=body(world, d(21), d(21))).json()
    assert client.post(f"/leave/requests/{third['id']}/submit").json() == {
        "error": "insufficient_balance"
    }


def test_br_leave_03_overlapping_requests_are_refused(client, world):
    submitted(client, world, "employee", d(0), d(2))
    as_(client, "employee")
    draft = client.post("/leave/requests", json=body(world, d(2), d(4), "unpaid")).json()
    assert client.post(f"/leave/requests/{draft['id']}/submit").json() == {"error": "overlap"}


def test_br_leave_03_morning_and_afternoon_of_the_same_day_do_not_overlap(client, world):
    submitted(client, world, "employee", d(0), d(2), end_half=True)
    request = submitted(client, world, "employee", d(2), d(3), "unpaid", start_half=True)
    assert request["working_days"] == 1.5


def test_br_leave_08_start_in_the_past_is_refused_except_recent_sick_leave(client, world):
    today = date.today()
    as_(client, "employee")
    past = client.post(
        "/leave/requests",
        json=body(world, (today - timedelta(10)).isoformat(), (today + timedelta(7)).isoformat()),
    ).json()
    assert client.post(f"/leave/requests/{past['id']}/submit").json() == {"error": "start_in_past"}
    sick = client.post(
        "/leave/requests",
        json=body(
            world, (today - timedelta(2)).isoformat(), (today + timedelta(7)).isoformat(), "sick"
        ),
    ).json()
    assert client.post(f"/leave/requests/{sick['id']}/submit").json()["status"] == "SUBMITTED"


def test_br_gen_07_request_goes_to_the_manager_or_to_hr_without_one(client, world):
    fatimas = submitted(client, world, "employee", d(0), d(1))
    omars = submitted(client, world, "omar", d(0), d(1))

    as_(client, "manager")
    assert [i["request"]["id"] for i in client.get("/leave/approvals").json()] == [fatimas["id"]]
    as_(client, "hr")
    assert {i["request"]["id"] for i in client.get("/leave/approvals").json()} == {
        fatimas["id"],
        omars["id"],
    }


# --- RUK-37: approve or reject ---


def test_inbox_shows_balance_after_approval_and_absent_colleagues(client, world, engine):
    with Session(engine) as s, s.begin():
        s.execute(
            text(
                "INSERT INTO leave_request (id, organization_id, employee_id, leave_type_id, "
                "start_date, end_date, start_half, end_half, working_days, status, "
                "created_at, updated_at) "
                "SELECT gen_random_uuid(), organization_id, id, :type, :start, :end, false, "
                "false, 1, 'APPROVED', now(), now() FROM employee WHERE first_name = 'Mehdi'"
            ),
            {"type": world["unpaid"], "start": MON, "end": MON},
        )
    request = submitted(client, world, "employee", d(0), d(2))
    as_(client, "manager")
    (item,) = client.get("/leave/approvals").json()
    assert item["request"]["id"] == request["id"]
    assert item["employee"] == "Fatima Test"
    assert item["department"] == "Opérations"
    assert item["available_after_approval"] == 7.0
    assert item["absent_colleagues"] == ["Mehdi Test"]


def test_approving_turns_reserved_days_into_used_days(client, world, engine):
    request = submitted(client, world, "employee", d(0), d(2))
    as_(client, "manager")
    approved = client.post(f"/leave/requests/{request['id']}/approve", json={})
    assert approved.json()["status"] == "APPROVED"

    as_(client, "employee")
    balance = annual_balance(client)
    assert (balance["approved"], balance["pending"], balance["available"]) == (3.0, 0.0, 7.0)
    assert audit_actions(engine, request["id"]) == [
        "leave_request.submit",
        "leave_request.approve",
    ]


def test_br_gen_06_rejecting_needs_a_comment_and_releases_the_days(client, world):
    request = submitted(client, world, "employee", d(0), d(2))
    as_(client, "manager")
    no_comment = client.post(f"/leave/requests/{request['id']}/reject", json={"comment": "  "})
    assert no_comment.json() == {"error": "comment_required"}
    rejected = client.post(
        f"/leave/requests/{request['id']}/reject", json={"comment": "Inventaire"}
    ).json()
    assert (rejected["status"], rejected["decision_comment"]) == ("REJECTED", "Inventaire")
    as_(client, "employee")
    assert annual_balance(client)["available"] == 10.0


def test_br_gen_03_nobody_approves_their_own_request_even_hr(client, world):
    request = submitted(client, world, "hr", d(0), d(1))
    response = client.post(f"/leave/requests/{request['id']}/approve", json={})
    assert (response.status_code, response.json()) == (403, {"error": "self_approval"})
    assert client.get("/leave/approvals").json() == []


def test_managers_cannot_decide_outside_their_team_but_hr_can(client, world):
    request = submitted(client, world, "omar", d(0), d(1))
    as_(client, "manager")
    response = client.post(f"/leave/requests/{request['id']}/approve", json={})
    assert (response.status_code, response.json()) == (403, {"error": "forbidden"})
    as_(client, "hr")
    assert client.post(f"/leave/requests/{request['id']}/approve", json={}).status_code == 200


def test_a_decided_request_cannot_be_decided_again(client, world):
    request = submitted(client, world, "employee", d(0), d(1))
    as_(client, "manager")
    client.post(f"/leave/requests/{request['id']}/approve", json={})
    again = client.post(f"/leave/requests/{request['id']}/reject", json={"comment": "Non"})
    assert (again.status_code, again.json()) == (409, {"error": "invalid_transition"})


# --- RUK-36: my requests and history ---


def test_my_requests_filter_by_status_and_show_the_history(client, world):
    first = submitted(client, world, "employee", d(0), d(1))
    submitted(client, world, "employee", d(7), d(8))
    as_(client, "manager")
    client.post(f"/leave/requests/{first['id']}/reject", json={"comment": "Période chargée"})

    as_(client, "employee")
    rejected = client.get("/leave/requests", params={"status": "REJECTED", "year": YEAR}).json()
    assert [r["id"] for r in rejected] == [first["id"]]
    assert rejected[0]["decision_comment"] == "Période chargée"
    assert client.get("/leave/requests", params={"status": "nope"}).status_code == 422

    history = client.get(f"/leave/requests/{first['id']}/history").json()
    assert [(h["action"], h["actor"], h["new_status"]) for h in history] == [
        ("submit", "Fatima Test", "SUBMITTED"),
        ("reject", "Rachid Test", "REJECTED"),
    ]
    assert history[1]["comment"] == "Période chargée"


# --- RUK-38 and RUK-39: cancellation ---


def test_br_leave_11_employee_cancels_submitted_or_approved_before_it_starts(client, world):
    pending = submitted(client, world, "employee", d(0), d(1))
    assert client.post(f"/leave/requests/{pending['id']}/cancel").json()["status"] == "CANCELLED"

    approved = submitted(client, world, "employee", d(7), d(8))
    as_(client, "manager")
    client.post(f"/leave/requests/{approved['id']}/approve", json={})
    as_(client, "employee")
    assert client.post(f"/leave/requests/{approved['id']}/cancel").json()["status"] == "CANCELLED"
    assert annual_balance(client)["available"] == 10.0


def test_br_leave_11_started_leave_cannot_be_cancelled_by_the_employee(client, world):
    today = date.today()
    request = submitted(
        client, world, "employee", today.isoformat(), (today + timedelta(7)).isoformat(), "unpaid"
    )
    as_(client, "manager")
    client.post(f"/leave/requests/{request['id']}/approve", json={})
    as_(client, "employee")
    assert client.post(f"/leave/requests/{request['id']}/cancel").json() == {
        "error": "already_started"
    }


def test_hr_cancels_approved_leave_with_a_reason(client, world, engine):
    request = submitted(client, world, "employee", d(0), d(1))
    as_(client, "manager")
    client.post(f"/leave/requests/{request['id']}/approve", json={})
    assert client.post(
        f"/leave/requests/{request['id']}/hr-cancel", json={"reason": "x"}
    ).json() == {"error": "forbidden"}

    as_(client, "hr")
    assert [a["request"]["id"] for a in client.get("/leave/approved?year=2030").json()] == [
        request["id"]
    ]
    blank = client.post(f"/leave/requests/{request['id']}/hr-cancel", json={"reason": " "})
    assert blank.json() == {"error": "comment_required"}
    done = client.post(f"/leave/requests/{request['id']}/hr-cancel", json={"reason": "Erreur"})
    assert done.json()["status"] == "CANCELLED"
    assert audit_actions(engine, request["id"])[-1] == "leave_request.hr_cancel"


# --- RUK-30 and RUK-31: balances ---


def test_br_leave_05_setting_an_opening_balance_again_adds_a_correcting_entry(client, world):
    payload = {
        "employee_id": str(world["fatima"]),
        "leave_type_id": str(world["annual"]),
        "period": YEAR,
        "days": 12.5,
    }
    as_(client, "employee")
    assert client.post("/leave/balances/opening", json=payload).status_code == 403

    as_(client, "hr")
    balance = client.post("/leave/balances/opening", json=payload).json()
    assert balance["opening"] == 12.5
    assert [e["days"] for e in balance["entries"]] == [10.0, 2.5]
    unpaid = client.post(
        "/leave/balances/opening", json={**payload, "leave_type_id": str(world["unpaid"])}
    )
    assert unpaid.json() == {"error": "leave_type_has_no_balance"}


def test_types_without_balance_show_days_taken_only(client, world):
    submitted(client, world, "employee", d(0), d(1), "unpaid")
    balances = client.get("/leave/balances", params={"year": YEAR}).json()
    unpaid = next(b for b in balances if b["leave_type"] == "Sans solde")
    assert (unpaid["available"], unpaid["pending"]) == (None, 2.0)


def test_managers_see_their_team_balances_but_employees_only_their_own(client, world):
    as_(client, "manager")
    assert annual_balance(client, employee_id=world["fatima"])["available"] == 10.0
    as_(client, "omar")
    response = client.get("/leave/balances", params={"employee_id": str(world["fatima"])})
    assert response.status_code == 403


# --- BR-GEN-01 and BR-GEN-02 ---


def test_br_gen_01_another_organization_cannot_reach_our_leave(client, world):
    request = submitted(client, world, "employee", d(0), d(1))
    as_(client, "outsider")
    assert client.get(f"/leave/requests/{request['id']}/history").status_code == 404
    assert client.post(
        f"/leave/requests/{request['id']}/hr-cancel", json={"reason": "x"}
    ).json() == {"error": "leave_request_not_found"}
    assert client.get("/leave/approvals").json() == []
    assert client.get("/leave/types").json() == []
    balances = client.get("/leave/balances", params={"employee_id": str(world["fatima"])})
    assert balances.status_code == 404


def test_br_gen_02_audit_log_is_append_only(client, world, engine):
    submitted(client, world, "employee", d(0), d(1))
    for statement in ("UPDATE audit_log SET action = 'x'", "DELETE FROM audit_log"):
        with Session(engine) as s, pytest.raises(DBAPIError, match="append-only"):
            s.execute(text(statement))
