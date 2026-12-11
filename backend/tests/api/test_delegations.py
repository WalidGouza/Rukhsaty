"""RUK-40: a manager names a delegate who approves while they are away."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from app.modules.employees.models import Employee
from tests.api.conftest import MON, as_

TODAY = datetime.now(UTC).date()


def delegate(client, org, to, *, start=TODAY, end=TODAY + timedelta(days=7), manager=None):
    return client.post(
        "/delegations",
        json={
            "manager_id": str(org[manager]) if manager else None,
            "delegate_id": str(org[to]),
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        },
    )


def inbox(client, who):
    as_(client, who)
    return [i["request"]["id"] for i in client.get("/leave/approvals").json()]


def test_br_gen_07_pending_and_new_requests_go_to_the_delegate(client, org, leave):
    before = leave("Fatima", approver="Rachid")
    assert inbox(client, "finance") == []
    as_(client, "manager")
    assert delegate(client, org, "Omar").status_code == 201
    after = leave("Fatima", MON + timedelta(days=1), approver="Rachid")
    assert inbox(client, "finance") == [before, after]
    assert client.get(f"/leave/requests/{before}/history").status_code == 200
    approved = client.post(f"/leave/requests/{before}/approve", json={})
    assert (approved.status_code, approved.json()["status"]) == (200, "APPROVED")
    assert inbox(client, "manager") == [after]  # the manager can still decide


def test_br_gen_07_outside_the_dates_the_delegate_decides_nothing(client, org, leave):
    request = leave("Fatima", approver="Rachid")
    as_(client, "manager")
    later = TODAY + timedelta(days=2)
    assert delegate(client, org, "Omar", start=later, end=later).status_code == 201
    assert inbox(client, "finance") == []
    assert client.post(f"/leave/requests/{request}/approve", json={}).status_code == 403


def test_a_cancelled_delegation_stops_at_once(client, org, leave):
    leave("Fatima", approver="Rachid")
    as_(client, "manager")
    created = delegate(client, org, "Omar").json()
    assert client.post(f"/delegations/{created['id']}/cancel").status_code == 204
    assert client.get("/delegations").json() == []
    assert client.post(f"/delegations/{created['id']}/cancel").status_code == 404
    assert inbox(client, "finance") == []
    as_(client, "manager")
    assert delegate(client, org, "Omar").status_code == 201  # the dates are free again


def test_br_gen_07_a_deactivated_delegate_is_ignored(client, org, engine, leave):
    """Were Fatima still the delegate, her own request would go up to Nadia."""
    leave("Fatima", approver="Rachid")
    as_(client, "manager")
    delegate(client, org, "Fatima")
    with Session(engine) as s, s.begin():
        s.get(Employee, org["Rachid"]).manager_id = org["Nadia"]
        s.get(Employee, org["Fatima"]).status = "deactivated"
    assert inbox(client, "admin") == []
    assert len(inbox(client, "manager")) == 1


def test_br_gen_03_the_delegates_own_request_goes_to_the_next_approver(client, org, engine, leave):
    """Rachid delegates to Fatima, his report. Her own request goes to Nadia, his manager."""
    with Session(engine) as s, s.begin():
        s.get(Employee, org["Rachid"]).manager_id = org["Nadia"]
    request = leave("Fatima", approver="Rachid")
    assert inbox(client, "admin") == []
    as_(client, "manager")
    delegate(client, org, "Fatima")
    assert inbox(client, "employee") == []
    refused = client.post(f"/leave/requests/{request}/approve", json={})
    assert (refused.status_code, refused.json()) == (403, {"error": "self_approval"})
    assert inbox(client, "admin") == [request]
    assert client.post(f"/leave/requests/{request}/approve", json={}).status_code == 200


def test_br_gen_03_with_no_next_approver_hr_decides(client, org, leave):
    request = leave("Fatima", approver="Rachid")
    as_(client, "manager")
    delegate(client, org, "Fatima")
    assert inbox(client, "hr") == [request]


def test_hr_delegates_for_anyone_and_sees_every_delegation(client, org, engine):
    as_(client, "hr")
    created = delegate(client, org, "Omar", manager="Rachid")
    assert created.status_code == 201
    assert (created.json()["manager"], created.json()["delegate"]) == ("Rachid Test", "Omar Test")
    assert client.get("/delegations").json() == [created.json()]
    as_(client, "manager")
    assert client.get("/delegations").json() == [created.json()]
    client.post(f"/delegations/{created.json()['id']}/cancel")
    with Session(engine) as s:
        entry = s.scalar(select(AuditLog).where(AuditLog.action == "delegation.created"))
        assert entry.new_value["delegate_employee_id"] == str(org["Omar"])
        assert s.scalar(select(AuditLog).where(AuditLog.action == "delegation.cancelled"))


def test_managers_delegate_only_for_themselves_and_employees_not_at_all(client, org):
    as_(client, "manager")
    assert delegate(client, org, "Omar", manager="Fatima").status_code == 403
    as_(client, "hr")
    theirs = delegate(client, org, "Omar", manager="Fatima").json()
    as_(client, "manager")
    assert client.get("/delegations").json() == []
    assert client.post(f"/delegations/{theirs['id']}/cancel").status_code == 403
    as_(client, "employee")
    assert delegate(client, org, "Omar").status_code == 403
    assert client.get("/delegations").status_code == 403
    assert client.get("/delegations/colleagues").status_code == 403


def test_a_delegate_must_be_able_to_sign_in_and_not_be_the_manager(client, org):
    as_(client, "manager")
    for who in ("Rachid", "Mehdi", "Old"):  # oneself, no account, deactivated
        response = delegate(client, org, who)
        assert (response.status_code, response.json()) == (422, {"error": "invalid_delegate"})
    colleagues = client.get("/delegations/colleagues").json()
    names = {c["name"]: c["manages"] for c in colleagues}
    assert (names["Rachid Test"], names["Omar Test"]) == (True, False)
    assert not {"Mehdi Test", "Old Test"} & set(names)


def test_delegation_dates_are_checked(client, org):
    as_(client, "manager")
    past = TODAY - timedelta(days=3)
    for dates in ({"start": past, "end": past}, {"start": TODAY, "end": past}):
        response = delegate(client, org, "Omar", **dates)
        assert response.json() == {"error": "invalid_delegation_dates"}
    assert delegate(client, org, "Omar").status_code == 201
    last = TODAY + timedelta(days=7)
    response = delegate(client, org, "Karim", start=last, end=last)
    assert (response.status_code, response.json()) == (409, {"error": "delegation_overlap"})


def test_br_gen_01_delegations_stay_in_the_organization(client, org):
    as_(client, "manager")
    assert delegate(client, org, "Outsider").json() == {"error": "invalid_delegate"}
    assert "Outsider Test" not in client.get("/delegations/colleagues").text
    ours = delegate(client, org, "Omar").json()
    as_(client, "outsider")
    assert client.get("/delegations").json() == []
    assert client.post(f"/delegations/{ours['id']}/cancel").status_code == 404
    assert delegate(client, org, "Outsider", manager="Rachid").status_code == 404
