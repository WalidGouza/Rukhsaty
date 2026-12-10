"""RUK-22/23/24/26/27: invitations, password resets, roles and deactivation."""

import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.modules.accounts.models import AccountLink
from app.modules.audit.models import AuditLog
from app.modules.auth.models import User
from app.modules.employees.models import Employee
from app.modules.leave.models import LeaveRequest, LeaveType
from app.modules.organizations.models import Organization
from tests.api.conftest import COOKIE, PASSWORD, as_, audit_entries, login

NEW_PASSWORD = "a-brand-new-password"


def token_of(link: str) -> str:
    return link.split("#")[1]


def mailed_token(mailer) -> str:
    return re.search(r"#(\S+)", mailer.sent[-1][2])[1]


def invite(client, org, who="Mehdi", email="mehdi@atlas.example", roles=("employee",), **over):
    return client.post(
        f"/employees/{org[who]}/invitation", json={"email": email, "roles": list(roles), **over}
    )


def invited(client, org, **kwargs) -> str:
    """Invites Mehdi as admin and returns the token."""
    response = invite(as_(client, "admin"), org, **kwargs)
    assert response.status_code == 201, response.json()
    client.cookies.clear()
    return token_of(response.json()["link"])


def accept(client, token, password=NEW_PASSWORD):
    return client.post("/auth/invitation/accept", json={"token": token, "password": password})


def get_user(engine, email) -> User:
    with Session(engine) as s:
        return s.scalars(select(User).where(User.email == email)).one()


def person(client, who) -> dict:
    """The row HR and Admin see on the people page."""
    return next(p for p in client.get("/employees").json() if p["first_name"] == who)


def set_domains(engine, *domains):
    with Session(engine) as s, s.begin():
        atlas = s.scalars(select(Organization).where(Organization.name == "Atlas")).one()
        atlas.email_domains = list(domains)


# --- RUK-22: invite ---


def test_admin_invites_an_employee_with_roles_and_an_expiring_link_is_sent(
    client, org, engine, mailer
):
    response = invite(as_(client, "admin"), org, roles=("employee", "finance"))
    assert response.status_code == 201
    body = response.json()
    expires = datetime.fromisoformat(body["expires_at"]) - datetime.now(UTC)
    assert timedelta(days=6, hours=23) < expires <= timedelta(days=7)
    assert body["email_sent"] is True
    ((to, _, mail),) = mailer.sent
    assert to == "mehdi@atlas.example"
    assert body["link"] in mail
    row = person(client, "Mehdi")
    assert (row["account"], row["roles"]) == ("invited", ["employee", "finance"])


def test_the_link_is_still_given_when_the_email_cannot_be_sent(client, org, mailer):
    mailer.down = True
    body = invite(as_(client, "admin"), org).json()
    assert body["email_sent"] is False
    assert body["link"]


def test_email_outside_the_domain_warns_but_can_be_confirmed(client, org, engine):
    set_domains(engine, "atlas.example")
    as_(client, "admin")
    outside = invite(client, org, email="mehdi@gmail.example")
    assert outside.status_code == 409
    assert outside.json() == {"error": "email_outside_domain"}
    confirmed = invite(client, org, email="mehdi@gmail.example", confirm_outside_domain=True)
    assert confirmed.status_code == 201


@pytest.mark.parametrize("domains", [(), ("ATLAS.example",)])
def test_no_warning_inside_the_domain_or_without_one(client, org, engine, domains):
    set_domains(engine, *domains)
    assert invite(as_(client, "admin"), org).status_code == 201


def test_email_of_an_active_user_is_refused(client, org):
    as_(client, "admin")
    taken = invite(client, org, email="Employee@atlas.example")
    assert (taken.status_code, taken.json()) == (409, {"error": "email_taken"})
    already = invite(client, org, who="Fatima", email="employee@atlas.example")
    assert (already.status_code, already.json()) == (409, {"error": "already_active"})


def test_hr_invites_with_the_employee_or_manager_role_only(client, org):
    as_(client, "hr")
    for role in ("hr", "finance", "admin"):
        assert invite(client, org, roles=("employee", role)).status_code == 403
    assert invite(client, org, roles=("employee", "manager")).status_code == 201


def test_hr_cannot_take_a_role_an_admin_gave_when_inviting_again(client, org):
    invited(client, org, roles=("employee", "finance"))
    assert invite(as_(client, "hr"), org, roles=("employee",)).status_code == 403


@pytest.mark.parametrize("who", ["employee", "manager", "finance"])
def test_others_cannot_manage_accounts(client, org, who):
    as_(client, who)
    assert invite(client, org).status_code == 403
    path = f"/employees/{org['Fatima']}"
    assert client.put(f"{path}/roles", json={"roles": ["admin"]}).status_code == 403
    assert client.post(f"{path}/deactivate").status_code == 403
    assert client.post(f"{path}/reactivate").status_code == 403


def test_managing_accounts_needs_a_session(client, org):
    assert invite(client, org).status_code == 401


def test_br_gen_01_people_of_another_organization_cannot_be_managed(client, org):
    as_(client, "admin")
    assert invite(client, org, who="Outsider").status_code == 404
    path = f"/employees/{org['Outsider']}"
    assert client.put(f"{path}/roles", json={"roles": ["employee"]}).status_code == 404
    assert client.post(f"{path}/deactivate").status_code == 404
    assert client.post(f"{path}/reactivate").status_code == 404


def test_br_gen_02_the_invitation_is_audited_without_its_token(client, org, engine):
    token = invited(client, org)
    (entry,) = audit_entries(engine, "user.invited")
    assert entry.actor_user_id == get_user(engine, "admin@atlas.example").id
    assert entry.new_value["email"] == "mehdi@atlas.example"
    assert entry.new_value["roles"] == ["employee"]
    assert token not in str(entry.new_value)


def test_inviting_again_replaces_the_link_and_can_correct_the_email(client, org):
    old = invited(client, org, email="typo@atlas.example")
    new = invited(client, org)
    assert accept(client, old).status_code == 410
    assert accept(client, new).status_code == 204
    assert login(client, "mehdi@atlas.example", NEW_PASSWORD).status_code == 204


def test_a_deactivated_employee_cannot_be_invited(client, org):
    response = invite(as_(client, "admin"), org, who="Old", email="old@atlas.example")
    assert response.json() == {"error": "account_deactivated"}


# --- RUK-23: accept ---


def test_accepting_activates_the_account_and_logs_in(client, org, engine):
    token = invited(client, org)
    check = client.post("/auth/invitation/check", json={"token": token})
    assert check.json() == {"email": "mehdi@atlas.example"}

    response = accept(client, token)
    assert response.status_code == 204
    assert "HttpOnly" in response.headers["set-cookie"]
    assert client.get("/me").json()["email"] == "mehdi@atlas.example"


def test_br_gen_02_activation_is_audited(client, org, engine):
    accept(client, invited(client, org))
    (entry,) = audit_entries(engine, "user.activated")
    assert (entry.old_value, entry.new_value) == ({"status": "invited"}, {"status": "active"})
    assert entry.actor_user_id == get_user(engine, "mehdi@atlas.example").id


def test_an_invitation_works_only_once(client, org):
    token = invited(client, org)
    accept(client, token)
    client.cookies.clear()
    again = accept(client, token, "another-password-entirely")
    assert (again.status_code, again.json()) == (410, {"error": "link_invalid"})
    assert COOKIE not in client.cookies
    assert login(client, "mehdi@atlas.example", NEW_PASSWORD).status_code == 204


def test_an_expired_or_unknown_invitation_is_refused(client, org, engine):
    token = invited(client, org)
    with engine.begin() as conn:
        conn.execute(text("UPDATE account_link SET expires_at = now() - interval '1 second'"))
    for bad in (token, "made-up"):
        assert client.post("/auth/invitation/check", json={"token": bad}).status_code == 410
        assert accept(client, bad).status_code == 410
    assert get_user(engine, "mehdi@atlas.example").status == "invited"


def test_the_token_is_stored_hashed(client, org, engine):
    token = invited(client, org)
    with Session(engine) as s:
        (link,) = s.scalars(select(AccountLink))
    assert token not in (link.token_hash, str(link.id))
    assert len(link.token_hash) == 64


@pytest.mark.parametrize("password", ["too-short", "x" * 73, "é" * 40])
def test_a_weak_password_is_refused_and_the_link_still_works(client, org, password):
    token = invited(client, org)
    response = accept(client, token, password)
    assert (response.status_code, response.json()) == (422, {"error": "weak_password"})
    assert accept(client, token).status_code == 204


def test_accepting_can_be_retried_after_the_auth_provider_fails(client, org, engine, provider):
    token = invited(client, org)
    provider.down = True
    assert accept(client, token).status_code == 503
    provider.down = False
    # An attempt that created the login but failed before saving: the login is reused
    user = get_user(engine, "mehdi@atlas.example")
    provider.admin_create_user(user.email, "password-of-first-try", user.id)
    assert accept(client, token).status_code == 204
    assert client.get("/me").status_code == 200


# --- RUK-24: reset ---


def request_reset(client, email="employee@atlas.example"):
    return client.post("/auth/password-reset", json={"email": email})


def confirm(client, token, password=NEW_PASSWORD):
    return client.post("/auth/password-reset/confirm", json={"token": token, "password": password})


def test_a_reset_request_always_gets_the_same_answer(client, org, mailer):
    real = request_reset(client)
    unknown = request_reset(client, "nobody@atlas.example")
    assert (real.status_code, real.content) == (unknown.status_code, unknown.content) == (204, b"")
    assert [to for to, _, _ in mailer.sent] == ["employee@atlas.example"]


def test_no_reset_link_for_an_account_that_is_not_active(client, org, mailer):
    invited(client, org)
    as_(client, "admin").post(f"/employees/{org['Fatima']}/deactivate")
    mailer.sent.clear()
    request_reset(client)
    request_reset(client, "mehdi@atlas.example")
    assert mailer.sent == []


def test_repeated_reset_requests_stop_sending_email(client, org, mailer):
    answers = {request_reset(client).status_code for _ in range(5)}
    assert answers == {204}
    assert len(mailer.sent) == 3


def test_a_reset_link_lasts_an_hour_and_works_once(client, org, engine, mailer):
    request_reset(client)
    with Session(engine) as s:
        (link,) = s.scalars(select(AccountLink))
    remaining = link.expires_at - datetime.now(UTC)
    assert timedelta(minutes=59) < remaining <= timedelta(hours=1)

    token = mailed_token(mailer)
    assert confirm(client, token).status_code == 204
    assert confirm(client, token, "yet-another-password").status_code == 410
    assert login(client, "employee@atlas.example", PASSWORD).status_code == 401
    assert login(client, "employee@atlas.example", NEW_PASSWORD).status_code == 204


def test_an_expired_reset_link_is_refused(client, org, engine, mailer):
    request_reset(client)
    with engine.begin() as conn:
        conn.execute(text("UPDATE account_link SET expires_at = now() - interval '1 second'"))
    assert confirm(client, mailed_token(mailer)).status_code == 410


def test_a_link_only_serves_its_own_purpose(client, org, mailer):
    request_reset(client)
    assert accept(client, mailed_token(mailer)).status_code == 410
    assert confirm(client, invited(client, org)).status_code == 410


def test_a_reset_ends_the_old_sessions_and_not_the_new_ones(client, org, provider, mailer):
    provider.clock_offset = -60
    as_(client, "employee")
    request_reset(client)
    assert client.get("/me").status_code == 200  # asking changes nothing
    confirm(client, mailed_token(mailer))
    assert client.get("/me").status_code == 401

    provider.clock_offset = 0
    with client.app.state.engine.begin() as conn:  # as if the reset was a few seconds ago
        conn.execute(
            text("UPDATE \"user\" SET sessions_valid_from = sessions_valid_from - interval '5s'")
        )
    login(client, "employee@atlas.example", NEW_PASSWORD)
    assert client.get("/me").status_code == 200


# --- RUK-26: roles ---


def set_roles(client, org, who, *roles):
    return client.put(f"/employees/{org[who]}/roles", json={"roles": list(roles)})


def test_admin_adds_and_removes_every_role(client, org):
    as_(client, "admin")
    everything = ["employee", "manager", "hr", "finance", "admin"]
    assert set_roles(client, org, "Fatima", *everything).status_code == 204
    assert person(client, "Fatima")["roles"] == everything
    assert set_roles(client, org, "Fatima", "employee").status_code == 204
    assert person(client, "Fatima")["roles"] == ["employee"]


def test_unknown_or_no_role_is_refused(client, org):
    as_(client, "admin")
    assert set_roles(client, org, "Fatima", "boss").status_code == 422
    assert set_roles(client, org, "Fatima").status_code == 422


def test_someone_without_an_account_has_no_roles(client, org):
    assert set_roles(as_(client, "admin"), org, "Mehdi", "employee").status_code == 409


def test_the_last_active_admin_keeps_the_role(client, org, engine):
    as_(client, "admin")
    refused = set_roles(client, org, "Nadia", "employee")
    assert (refused.status_code, refused.json()) == (409, {"error": "last_admin"})

    # An invited admin does not count: nobody could log in
    invite(client, org, roles=("admin",))
    assert set_roles(client, org, "Nadia", "employee").status_code == 409

    set_roles(client, org, "Fatima", "employee", "admin")
    assert set_roles(client, org, "Nadia", "employee").status_code == 204


def test_br_gen_02_role_changes_apply_to_the_next_request_and_are_audited(client, org, engine):
    fatima = TestClient(client.app)
    as_(fatima, "employee")
    assert fatima.get("/employees").status_code == 403
    set_roles(as_(client, "admin"), org, "Fatima", "employee", "hr")
    assert fatima.get("/employees").status_code == 200

    (entry,) = audit_entries(engine, "user.roles_changed")
    assert entry.actor_user_id == get_user(engine, "admin@atlas.example").id
    assert entry.entity_id == get_user(engine, "employee@atlas.example").id
    assert entry.old_value == {"roles": ["employee"]}
    assert entry.new_value == {"roles": ["employee", "hr"]}


def test_hr_changes_only_the_employee_and_manager_roles(client, org):
    as_(client, "hr")
    assert set_roles(client, org, "Fatima", "employee", "manager").status_code == 204
    for role in ("hr", "finance", "admin"):
        assert set_roles(client, org, "Fatima", "employee", "manager", role).status_code == 403
    assert set_roles(client, org, "Karim", "employee", "hr", "admin").status_code == 403
    assert set_roles(client, org, "Nadia", "employee").status_code == 403
    # Finance keeps that role while HR adds another
    assert set_roles(client, org, "Omar", "employee", "manager", "finance").status_code == 204


# --- RUK-27: deactivate and reactivate ---


def deactivate(client, org, who):
    return client.post(f"/employees/{org[who]}/deactivate")


def reactivate(client, org, who):
    return client.post(f"/employees/{org[who]}/reactivate")


def add_request(engine, org, requester, approver, status="SUBMITTED"):
    """A leave request waiting for approver; returns its id."""
    with Session(engine) as s, s.begin():
        employee = s.get(Employee, org[requester])
        leave_type = s.scalar(select(LeaveType)) or LeaveType(
            organization_id=employee.organization_id, name="Congé", uses_balance=False
        )
        s.add(leave_type)
        s.flush()
        request = LeaveRequest(
            organization_id=employee.organization_id,
            employee_id=employee.id,
            leave_type_id=leave_type.id,
            start_date=datetime(2030, 3, 4).date(),
            end_date=datetime(2030, 3, 5).date(),
            working_days=2,
            status=status,
            approver_employee_id=org[approver] if approver else None,
        )
        s.add(request)
        s.flush()
        return request.id


def approver_of(engine, request_id):
    with Session(engine) as s:
        return s.get(LeaveRequest, request_id).approver_employee_id


def test_br_gen_05_a_deactivated_user_is_out_at_once_and_can_come_back(client, org, provider):
    provider.clock_offset = -60
    fatima = TestClient(client.app)
    as_(fatima, "employee")
    as_(client, "admin")
    assert deactivate(client, org, "Fatima").status_code == 204
    assert fatima.get("/me").status_code == 401
    refused = login(fatima, "employee@atlas.example")
    assert refused.json() == {"error": "account_inactive"}

    assert reactivate(client, org, "Fatima").status_code == 204
    assert fatima.get("/me").status_code == 401  # the old session stays dead
    provider.clock_offset = 0
    assert login(fatima, "employee@atlas.example").status_code == 204


def test_br_gen_05_history_stays_visible(client, org, engine):
    add_request(engine, org, "Fatima", "Rachid", status="APPROVED")
    as_(client, "admin")
    deactivate(client, org, "Fatima")
    row = person(client, "Fatima")
    assert (row["status"], row["account"]) == ("deactivated", "deactivated")
    assert row["roles"] == ["employee"]
    client.cookies.clear()
    approved = as_(client, "hr").get("/leave/approved", params={"year": 2030})
    assert [r["employee"] for r in approved.json()] == ["Fatima Test"]


def test_br_gen_07_pending_requests_move_to_the_approvers_manager(client, org, engine):
    pending = add_request(engine, org, "Mehdi", "Fatima")
    decided = add_request(engine, org, "Mehdi", "Fatima", status="APPROVED")
    deactivate(as_(client, "admin"), org, "Fatima")
    assert approver_of(engine, pending) == org["Rachid"]
    assert approver_of(engine, decided) == org["Fatima"]

    (entry,) = audit_entries(engine, "leave_request.reroute")
    assert entry.entity_id == pending
    assert entry.old_value == {"approver_employee_id": str(org["Fatima"])}
    assert entry.new_value == {"approver_employee_id": str(org["Rachid"])}

    as_(client, "manager")
    assert [i["request"]["id"] for i in client.get("/leave/approvals").json()] == [str(pending)]


def test_br_gen_07_pending_requests_go_to_hr_when_there_is_no_manager(client, org, engine):
    pending = add_request(engine, org, "Fatima", "Rachid")
    deactivate(as_(client, "admin"), org, "Rachid")
    assert approver_of(engine, pending) is None


def test_br_gen_03_a_rerouted_request_never_reaches_its_own_author(client, org, engine):
    pending = add_request(engine, org, "Rachid", "Fatima")  # Fatima's manager is Rachid
    deactivate(as_(client, "admin"), org, "Fatima")
    assert approver_of(engine, pending) is None


def test_br_gen_02_both_actions_are_audited_and_nothing_is_deleted(client, org, engine):
    as_(client, "admin")
    deactivate(client, org, "Fatima")
    deactivate(client, org, "Fatima")  # already done: no second entry
    reactivate(client, org, "Fatima")
    with Session(engine) as s:
        actions = list(s.scalars(select(AuditLog.action).order_by(AuditLog.id)))
    assert sorted(actions) == [
        "employee.deactivated",
        "employee.reactivated",
        "user.deactivated",
        "user.reactivated",
    ]


def test_hr_deactivates_employees_and_managers_only(client, org):
    as_(client, "hr")
    for who in ("Karim", "Nadia", "Omar"):
        assert deactivate(client, org, who).status_code == 403
    assert deactivate(client, org, "Fatima").status_code == 204
    assert deactivate(client, org, "Mehdi").status_code == 204  # no account: only the record
    assert deactivate(client, org, "Rachid").status_code == 204


def test_the_last_active_admin_cannot_be_deactivated(client, org):
    as_(client, "admin")
    assert deactivate(client, org, "Nadia").json() == {"error": "last_admin"}
    set_roles(client, org, "Fatima", "admin")
    assert deactivate(client, org, "Nadia").status_code == 204


def test_deactivating_cancels_the_invitation(client, org):
    token = invited(client, org)
    as_(client, "admin")
    deactivate(client, org, "Mehdi")
    assert accept(client, token).status_code == 410
    reactivate(client, org, "Mehdi")
    assert person(client, "Mehdi")["account"] == "invited"
    assert accept(client, token).status_code == 410  # a new invitation is needed
