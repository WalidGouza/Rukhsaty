"""RUK-52: supporting documents on leave requests (BR-LEAVE-09, decision 0006)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.leave.models import LeaveDocument, LeaveType
from app.modules.leave.service import add_default_types
from app.modules.organizations.models import Organization
from scripts import purge_documents
from tests.api.conftest import MON, as_, audit_entries

PDF = b"%PDF-1.7 synthetic"
JPEG = b"\xff\xd8\xff synthetic"
PNG = b"\x89PNG\r\n\x1a\n synthetic"
MAX = 5 * 1024 * 1024


def url(request):
    return f"/leave/requests/{request}/document"


def attach(client, request, content=PDF):
    return client.put(url(request), content=content)


def require(engine, leave, above=None):
    with Session(engine) as s, s.begin():
        leave_type = s.get(LeaveType, leave.types["unpaid"])
        leave_type.requires_document = True
        leave_type.document_above_days = above


def submit(client, request):
    return client.post(f"/leave/requests/{request}/submit")


@pytest.fixture
def given(client, org, leave):
    """A submitted request of Fatima's, with a document."""
    request = leave("Fatima", status="DRAFT")
    as_(client, "employee")
    assert attach(client, request).status_code == 204
    assert submit(client, request).status_code == 200
    return request


def test_br_leave_09_a_missing_document_refuses_the_submission(client, org, leave, engine):
    require(engine, leave)
    request = leave("Fatima", status="DRAFT")
    as_(client, "employee")
    refused = submit(client, request)
    assert (refused.status_code, refused.json()) == (422, {"error": "document_required"})
    attach(client, request)
    assert submit(client, request).status_code == 200


def test_br_leave_09_only_longer_leave_needs_it_when_hr_says_so(client, org, leave, engine):
    require(engine, leave, above=4)
    four = leave("Fatima", MON, MON + timedelta(days=3), status="DRAFT")
    five = leave("Fatima", MON + timedelta(days=7), MON + timedelta(days=11), status="DRAFT")
    as_(client, "employee")
    assert submit(client, four).status_code == 200
    assert submit(client, five).json() == {"error": "document_required"}


def test_br_leave_09_a_new_organization_asks_above_4_days_of_sick_leave(engine):
    with Session(engine) as s:
        new = Organization(name="New")
        s.add(new)
        s.flush()
        sick = add_default_types(s, new.id)["Congé maladie"]
        assert (sick.requires_document, sick.document_above_days) == (True, 4)


def test_hr_sets_when_a_document_is_needed(client, org, leave):
    as_(client, "hr")
    body = {"name": "Maladie", "uses_balance": False, "requires_document": True}
    created = client.post("/leave/types", json=body | {"document_above_days": 4}).json()
    assert created["document_above_days"] == 4
    path = f"/leave/types/{created['id']}"
    always = client.put(path, json=body | {"document_above_days": None}).json()
    assert (always["requires_document"], always["document_above_days"]) == (True, None)
    never = client.put(
        path, json=body | {"requires_document": False, "document_above_days": 4}
    ).json()
    assert (never["requires_document"], never["document_above_days"]) == (False, None)
    assert client.put(path, json=body | {"document_above_days": 0}).status_code == 422


@pytest.mark.parametrize(
    ("content", "media_type", "name"),
    [
        (PDF, "application/pdf", "justificatif.pdf"),
        (JPEG, "image/jpeg", "justificatif.jpg"),
        (PNG, "image/png", "justificatif.png"),
    ],
)
def test_a_pdf_or_photo_comes_back_as_it_was(client, org, leave, content, media_type, name):
    request = leave("Fatima", status="DRAFT")
    as_(client, "employee")
    assert attach(client, request, content).status_code == 204
    found = client.get(url(request))
    assert (found.status_code, found.content) == (200, content)
    assert found.headers["content-type"] == media_type
    assert found.headers["content-disposition"] == f'attachment; filename="{name}"'
    assert found.headers["x-content-type-options"] == "nosniff"
    assert found.headers["cache-control"] == "no-store"


def test_other_files_and_large_files_are_refused(client, org, leave):
    request = leave("Fatima", status="DRAFT")
    as_(client, "employee")
    for content in (b"", b"<script>alert(1)</script>", b"PK\x03\x04"):
        refused = client.put(
            url(request), content=content, headers={"content-type": "application/pdf"}
        )
        assert (refused.status_code, refused.json()) == (422, {"error": "document_type"})
    large = attach(client, request, PDF.ljust(MAX + 1))
    assert (large.status_code, large.json()) == (413, {"error": "document_too_large"})

    def chunks():  # no Content-Length
        yield PDF.ljust(MAX)
        yield b"x"

    assert client.put(url(request), content=chunks()).status_code == 413
    assert client.get(url(request)).json() == {"error": "document_not_found"}
    assert attach(client, request, PDF.ljust(MAX)).status_code == 204


def test_a_request_says_whether_it_has_a_document(client, org, leave):
    request = leave("Fatima", status="DRAFT")
    as_(client, "employee")

    def has():
        return [r["has_document"] for r in client.get("/leave/requests").json()]

    assert has() == [False]
    attach(client, request)
    assert has() == [True]
    assert client.delete(url(request)).status_code == 204
    assert has() == [False]
    assert client.delete(url(request)).status_code == 404


def test_a_document_changes_only_while_the_request_is_a_draft(client, given):
    assert attach(client, given, PNG).json() == {"error": "not_a_draft"}
    assert client.delete(url(given)).json() == {"error": "not_a_draft"}


def test_the_employee_and_hr_open_it_and_nobody_else(client, given):
    for who in ("employee", "hr"):
        as_(client, who)
        assert client.get(url(given)).content == PDF
    for who in ("manager", "finance", "admin"):
        as_(client, who)
        assert client.get(url(given)).status_code == 403
    # The manager only sees that there is one
    as_(client, "manager")
    assert client.get("/leave/approvals").json()[0]["request"]["has_document"] is True


def test_a_delegate_does_not_open_it(client, org, given):
    as_(client, "manager")
    today = datetime.now(UTC).date().isoformat()
    body = {"delegate_id": str(org["Omar"]), "start_date": today, "end_date": today}
    assert client.post("/delegations", json=body).status_code == 201
    as_(client, "finance")
    assert len(client.get("/leave/approvals").json()) == 1
    assert client.get(url(given)).status_code == 403


def test_a_draft_stays_private_even_from_hr(client, org, leave):
    request = leave("Fatima", status="DRAFT")
    as_(client, "employee")
    attach(client, request)
    as_(client, "hr")
    assert client.get(url(request)).status_code == 403
    assert attach(client, request).status_code == 404
    assert client.delete(url(request)).status_code == 404


def test_br_gen_01_documents_stay_in_the_organization(client, given):
    as_(client, "outsider")  # their HR
    assert client.get(url(given)).status_code == 404
    client.cookies.clear()
    assert client.get(url(given)).status_code == 401
    assert attach(client, given).status_code == 401


def test_br_gen_02_every_use_of_a_document_is_audited(client, org, leave, engine):
    request = leave("Fatima", status="DRAFT")
    as_(client, "employee")
    attach(client, request)
    attach(client, request, PNG)
    client.get(url(request))
    client.delete(url(request))
    for action in ("added", "replaced", "opened", "removed"):
        (entry,) = audit_entries(engine, f"leave_document.{action}")
        assert entry.new_value == {"leave_request_id": request}
        assert entry.actor_user_id


def test_deleting_a_draft_deletes_its_document(client, org, leave, engine):
    request = leave("Fatima", status="DRAFT")
    as_(client, "employee")
    attach(client, request)
    assert client.delete(f"/leave/requests/{request}").status_code == 204
    with Session(engine) as s:
        assert s.scalars(select(LeaveDocument)).all() == []
    assert len(audit_entries(engine, "leave_document.removed")) == 1


def test_documents_are_deleted_12_months_after_the_leave_ends(client, org, leave, engine):
    today = datetime.now(UTC).date()
    kept = leave("Fatima", today - timedelta(days=363), status="APPROVED")
    old = leave("Fatima", today - timedelta(days=368), status="APPROVED")
    foreign = leave("Outsider", today - timedelta(days=368), status="APPROVED", kind="foreign")
    with Session(engine) as s, s.begin():
        for request, organization_id in (
            (kept, leave.organization_id),
            (old, leave.organization_id),
            (foreign, s.get(LeaveType, leave.types["foreign"]).organization_id),
        ):
            s.add(
                LeaveDocument(
                    organization_id=organization_id,
                    leave_request_id=request,
                    content_type="application/pdf",
                    content=PDF,
                )
            )
    assert purge_documents.run(engine) == 2
    assert purge_documents.run(engine) == 0
    as_(client, "employee")
    found = {r["id"]: r["has_document"] for r in client.get("/leave/requests").json()}
    assert found == {kept: True, old: False}  # the request itself stays
    entries = audit_entries(engine, "leave_document.expired")
    assert {e.new_value["leave_request_id"] for e in entries} == {old, foreign}
    assert {e.actor_user_id for e in entries} == {None}
