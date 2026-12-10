"""RUK-29: HR defines the leave types; new organizations start with labelled defaults."""

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.leave.models import LeaveBalanceEntry, LeaveType
from app.modules.leave.service import add_default_types
from tests.api.conftest import as_, audit_entries

PATH = "/leave/types"
FULL = {
    "name": "Congé parental",
    "uses_balance": True,
    "accrual_days_per_month": 1.25,
    "carry_over_limit": 5.5,
    "half_days_allowed": False,
    "requires_document": True,
    "fixed_days_per_event": 10.5,
    "backdating_limit_days": 7,
}


@pytest.fixture
def org_id(org, engine):
    with Session(engine) as s:
        return s.scalar(select(User.organization_id).where(User.email == "hr@atlas.example"))


@pytest.fixture
def defaults(org_id, engine):
    with Session(engine) as s, s.begin():
        return {name: t.id for name, t in add_default_types(s, org_id).items()}


def create(client, **over):
    response = client.post(PATH, json={**FULL, **over})
    assert response.status_code == 201, response.json()
    return response.json()


def edit(client, type_id, **over):
    return client.put(f"{PATH}/{type_id}", json={**FULL, **over})


def test_hr_sets_and_edits_every_setting(client, org):
    as_(client, "hr")
    created = create(client)
    assert {k: created[k] for k in FULL} == FULL

    other = {
        "name": "Congé parental bis",
        "uses_balance": False,
        "accrual_days_per_month": None,
        "carry_over_limit": None,
        "half_days_allowed": True,
        "requires_document": False,
        "fixed_days_per_event": None,
        "backdating_limit_days": 0,
    }
    assert edit(client, created["id"], **other).status_code == 200
    (listed,) = client.get(PATH).json()
    assert {k: listed[k] for k in other} == other


def test_default_types_exist_with_values_labelled_to_verify(client, defaults):
    types = {t["name"]: t for t in as_(client, "hr").get(PATH).json()}
    assert set(types) == {
        "Congé annuel",
        "Congé maladie",
        "Congé sans solde",
        "Congé exceptionnel",
    }
    assert all(t["to_verify"] for t in types.values())
    assert [n for n, t in types.items() if t["uses_balance"]] == ["Congé annuel"]


def test_saving_a_default_type_confirms_its_values(client, defaults):
    as_(client, "hr")
    saved = edit(client, defaults["Congé annuel"], name="Congé annuel")
    assert saved.json()["to_verify"] is False
    assert create(client)["to_verify"] is False


@pytest.mark.parametrize("used_by", ["request", "balance"])
def test_br_gen_04_a_used_type_keeps_its_balance_setting(client, org, org_id, engine, used_by):
    as_(client, "hr")
    leave_type = create(client, uses_balance=used_by == "balance")
    if used_by == "request":
        body = {
            "leave_type_id": leave_type["id"],
            "start_date": "2030-03-04",
            "end_date": "2030-03-04",
        }
        assert client.post("/leave/requests", json=body).status_code == 201
    else:
        with Session(engine) as s, s.begin():
            s.add(
                LeaveBalanceEntry(
                    organization_id=org_id,
                    employee_id=org["Fatima"],
                    leave_type_id=leave_type["id"],
                    period=2030,
                    kind="opening",
                    days=10,
                )
            )

    refused = edit(client, leave_type["id"], uses_balance=used_by == "request")
    assert (refused.status_code, refused.json()) == (409, {"error": "leave_type_in_use"})
    # Everything else can still change
    same = edit(client, leave_type["id"], uses_balance=used_by == "balance", name="Nouveau nom")
    assert same.json()["name"] == "Nouveau nom"


def test_an_unused_type_can_change_its_balance_setting(client, org):
    as_(client, "hr")
    assert edit(client, create(client)["id"], uses_balance=False).json()["uses_balance"] is False


def test_archiving_is_final_and_nothing_can_be_deleted(client, org):
    as_(client, "hr")
    type_id = create(client)["id"]
    assert client.delete(f"{PATH}/{type_id}").status_code == 405
    assert client.post(f"{PATH}/{type_id}/archive").json()["archived"] is True
    assert edit(client, type_id).json() == {"error": "leave_type_archived"}
    assert client.post(PATH, json=FULL).json() == {"error": "leave_type_exists"}


def test_names_are_trimmed_and_required(client, org):
    as_(client, "hr")
    assert create(client, name="  Formation ")["name"] == "Formation"
    assert client.post(PATH, json={**FULL, "name": "Formation "}).status_code == 409
    assert client.post(PATH, json={**FULL, "name": "   "}).status_code == 422


def test_hr_and_admin_only_can_change_leave_types(client, defaults):
    type_id = defaults["Congé annuel"]
    for who in ("employee", "manager", "finance"):
        as_(client, who)
        assert client.post(PATH, json=FULL).status_code == 403
        assert edit(client, type_id).status_code == 403
        assert client.post(f"{PATH}/{type_id}/archive").status_code == 403
    as_(client, "admin")
    assert edit(client, type_id).status_code == 200
    assert create(client, name="Formation")


def test_br_gen_01_each_company_has_its_own_leave_types(client, defaults):
    as_(client, "outsider")
    assert client.get(PATH, params={"include_archived": True}).json() == []
    assert edit(client, defaults["Congé annuel"]).status_code == 404
    assert client.post(f"{PATH}/{defaults['Congé annuel']}/archive").status_code == 404
    create(client, name="Congé annuel")  # the same name is free in another company


def test_br_gen_02_changes_are_audited_with_old_and_new_values(client, defaults, engine):
    as_(client, "hr")
    edit(client, defaults["Congé annuel"], name="Congé annuel", carry_over_limit=3)
    (entry,) = audit_entries(engine, "leave_type.changed")
    assert entry.entity_id == defaults["Congé annuel"]
    assert (entry.old_value["carry_over_limit"], entry.old_value["to_verify"]) == (None, True)
    assert (float(entry.new_value["carry_over_limit"]), entry.new_value["to_verify"]) == (3, False)


def test_default_types_belong_to_the_organization_they_were_added_to(defaults, org_id, engine):
    with Session(engine) as s:
        assert set(s.scalars(select(LeaveType.organization_id))) == {org_id}
