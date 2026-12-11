"""RUK-43: in-app notifications when a request needs someone or changes."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.employees.models import Employee
from app.modules.notifications.models import Notification
from tests.api.conftest import MON, as_

TODAY = datetime.now(UTC).date()


def submit(client, leave, who="employee", name="Fatima", **extra):
    request = leave(name, status="DRAFT", **extra)
    as_(client, who)
    assert client.post(f"/leave/requests/{request}/submit").status_code == 200
    return request


def act(client, who, request, action, **body):
    as_(client, who)
    response = client.post(f"/leave/requests/{request}/{action}", json=body)
    assert response.status_code == 200, response.text


def inbox(client, who):
    as_(client, who)
    response = client.get("/notifications")
    assert response.status_code == 200
    return response.json()


def kinds(client, who):
    return [(i["kind"], i["entity_id"]) for i in inbox(client, who)["items"]]


def test_a_submitted_request_notifies_its_approver_only(client, org, leave):
    request = submit(client, leave)
    found = inbox(client, "manager")
    assert found["unread"] == 1
    (item,) = found["items"]
    assert (item["kind"], item["entity_id"]) == ("leave_to_approve", request)
    assert (item["employee"], item["leave_type"]) == ("Fatima Test", "Sans solde")
    assert (item["start_date"], item["end_date"]) == (MON.isoformat(), MON.isoformat())
    assert item["read"] is False
    for other in ("employee", "hr", "admin", "finance"):
        assert inbox(client, other) == {"unread": 0, "items": []}


def test_br_gen_07_the_delegate_is_notified_instead_of_the_manager(client, org, leave):
    as_(client, "manager")
    dates = {"start_date": TODAY.isoformat(), "end_date": (TODAY + timedelta(days=7)).isoformat()}
    client.post("/delegations", json={"delegate_id": str(org["Omar"]), **dates})
    request = submit(client, leave)
    assert kinds(client, "finance") == [("leave_to_approve", request)]
    assert kinds(client, "manager") == []


def test_br_gen_03_the_delegates_own_request_notifies_the_next_approver(client, org, leave):
    as_(client, "manager")
    dates = {"start_date": TODAY.isoformat(), "end_date": TODAY.isoformat()}
    client.post("/delegations", json={"delegate_id": str(org["Fatima"]), **dates})
    request = submit(client, leave)
    assert kinds(client, "hr") == [("leave_to_approve", request)]
    assert kinds(client, "employee") == []


def test_br_gen_07_with_no_manager_hr_is_notified_but_never_the_requester(client, org, leave):
    request = submit(client, leave, "manager", "Rachid")
    assert kinds(client, "hr") == [("leave_to_approve", request)]
    submit(client, leave, "hr", "Karim")
    assert kinds(client, "hr") == [("leave_to_approve", request)]


def test_hr_is_notified_when_the_approver_cannot_sign_in(client, org, leave, engine):
    with Session(engine) as s, s.begin():
        s.get(Employee, org["Fatima"]).manager_id = org["Mehdi"]
        s.get(Employee, org["Mehdi"]).manager_id = None
    request = submit(client, leave)
    assert kinds(client, "hr") == [("leave_to_approve", request)]


def test_br_gen_07_a_deactivated_managers_requests_notify_the_next_approver(client, org, leave):
    request = submit(client, leave)
    as_(client, "hr")
    assert client.post(f"/employees/{org['Rachid']}/deactivate").status_code == 204
    assert kinds(client, "hr") == [("leave_to_approve", request)]


def test_the_employee_is_notified_of_the_decision(client, org, leave):
    yes = submit(client, leave)
    no = submit(client, leave, start=MON + timedelta(days=1))
    act(client, "manager", yes, "approve")
    act(client, "manager", no, "reject", comment="Équipe incomplète, secret")
    assert kinds(client, "employee") == [("leave_rejected", no), ("leave_approved", yes)]
    # The comment stays on the request
    assert "secret" not in client.get("/notifications").text


def test_hr_cancelling_notifies_the_employee_and_their_manager(client, org, leave):
    request = leave("Fatima", status="APPROVED", approver="Rachid")
    act(client, "hr", request, "hr-cancel", reason="Erreur de saisie")
    assert kinds(client, "employee") == [("leave_cancelled", request)]
    assert kinds(client, "manager") == [("team_leave_cancelled", request)]
    assert kinds(client, "hr") == []
    assert "Erreur" not in client.get("/notifications").text


def test_hr_cancelling_their_own_leave_is_not_notified(client, org, leave):
    act(client, "hr", leave("Karim", status="APPROVED"), "hr-cancel", reason="Erreur")
    assert kinds(client, "hr") == []


def test_br_leave_11_cancelling_approved_leave_notifies_the_manager_or_hr(client, org, leave):
    theirs = leave("Fatima", status="APPROVED", approver="Rachid")
    act(client, "employee", theirs, "cancel")
    assert kinds(client, "manager") == [("team_leave_cancelled", theirs)]
    assert kinds(client, "employee") == []
    no_manager = leave("Rachid", status="APPROVED")
    act(client, "manager", no_manager, "cancel")
    assert kinds(client, "hr") == [("team_leave_cancelled", no_manager)]


def test_a_cancelled_or_decided_request_is_no_longer_unread(client, org, leave):
    request = submit(client, leave)
    act(client, "employee", request, "cancel")
    found = inbox(client, "manager")
    assert (found["unread"], [i["read"] for i in found["items"]]) == (0, [True])
    second = submit(client, leave, start=MON + timedelta(days=1))
    act(client, "hr", second, "approve")  # decided by someone else
    assert inbox(client, "manager")["unread"] == 0


def test_a_refused_submission_notifies_nobody(client, org, leave):
    submit(client, leave)
    twice = leave("Fatima", status="DRAFT")
    as_(client, "employee")
    assert client.post(f"/leave/requests/{twice}/submit").status_code == 409
    assert len(kinds(client, "manager")) == 1


def test_one_or_all_notifications_are_marked_read(client, org, leave):
    for offset in range(3):
        submit(client, leave, start=MON + timedelta(days=offset))
    items = inbox(client, "manager")["items"]
    path = f"/notifications/{items[0]['id']}/read"
    assert client.post(path).status_code == 204
    assert client.post(path).status_code == 204  # again: nothing changes
    found = client.get("/notifications").json()
    assert (found["unread"], [i["read"] for i in found["items"]]) == (2, [True, False, False])
    assert client.post("/notifications/read-all").status_code == 204
    assert client.get("/notifications").json()["unread"] == 0


def test_the_counter_counts_more_than_the_list_shows(client, org, leave, engine):
    request = submit(client, leave)
    with Session(engine) as s, s.begin():
        first = s.scalar(select(Notification))
        fields = ("organization_id", "user_id", "kind", "entity_id", "data")
        copy = {f: getattr(first, f) for f in fields}
        s.add_all(Notification(**copy) for _ in range(51))
    found = inbox(client, "manager")
    assert (found["unread"], len(found["items"])) == (52, 50)
    assert found["items"][0]["entity_id"] == request


def test_br_gen_01_notifications_belong_to_one_person(client, org, leave):
    submit(client, leave)
    item = inbox(client, "manager")["items"][0]
    for who in ("hr", "employee", "outsider"):
        assert inbox(client, who)["items"] == []
        response = client.post(f"/notifications/{item['id']}/read")
        assert (response.status_code, response.json()) == (
            404,
            {"error": "notification_not_found"},
        )
        client.post("/notifications/read-all")
    assert inbox(client, "manager")["unread"] == 1
    client.cookies.clear()
    assert client.get("/notifications").status_code == 401
