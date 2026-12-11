"""RUK-41: approvers are warned when too many people of a department would be absent."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from tests.api.conftest import MON, as_


def set_threshold(client, org, value, who="hr"):
    as_(client, who)
    return client.put(f"/departments/{org['Opérations']}/max-absent", json={"max_absent": value})


def coverage(client):
    as_(client, "manager")
    (item,) = client.get("/leave/approvals").json()
    return item["max_absent"], item["coverage"]


def test_br_leave_12_warns_about_the_days_above_the_threshold(client, org, leave):
    assert set_threshold(client, org, 1).json()["max_absent"] == 1
    leave("Mehdi", MON + timedelta(days=1), MON + timedelta(days=2), status="APPROVED")
    request = leave("Fatima", MON, MON + timedelta(days=2), approver="Rachid")
    limit, days = coverage(client)
    assert limit == 1
    assert [d["day"] for d in days] == ["2030-03-05", "2030-03-06"]
    assert days[0]["absent"] == ["Fatima Test", "Mehdi Test"]
    # a warning, never a block
    assert client.post(f"/leave/requests/{request}/approve", json={}).status_code == 200


def test_br_leave_12_no_warning_at_the_threshold_without_one_or_on_rest_days(client, org, leave):
    leave("Mehdi", MON + timedelta(days=4), MON + timedelta(days=7), status="APPROVED")
    leave("Fatima", MON + timedelta(days=5), MON + timedelta(days=7), approver="Rachid")
    assert coverage(client) == (None, [])
    set_threshold(client, org, 2)
    assert coverage(client) == (2, [])
    set_threshold(client, org, 1)
    assert [d["day"] for d in coverage(client)[1]] == ["2030-03-11"]  # not the weekend


def test_br_leave_12_pending_leave_and_other_departments_do_not_count(client, org, leave):
    set_threshold(client, org, 1)
    leave("Mehdi")  # submitted only
    leave("Omar", status="APPROVED")  # no department
    leave("Fatima", approver="Rachid")
    assert coverage(client) == (1, [])


def test_only_hr_sets_the_threshold_and_it_is_audited(client, org, engine):
    for who in ("manager", "admin", "employee"):
        assert set_threshold(client, org, 1, who).status_code == 403
    assert set_threshold(client, org, 1, "outsider").status_code == 404  # BR-GEN-01
    assert set_threshold(client, org, -1).status_code == 422
    assert set_threshold(client, org, 3).status_code == 200
    assert set_threshold(client, org, None).json()["max_absent"] is None
    with Session(engine) as s:
        entries = s.scalars(
            select(AuditLog).where(AuditLog.action == "department.max_absent_changed")
        ).all()
    assert len(entries) == 2
