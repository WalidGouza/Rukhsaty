"""RUK-25: HR manages departments and employee records."""

from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from app.modules.auth.models import User
from app.modules.employees.models import Department, Employee, RoleAssignment
from app.modules.organizations.models import Organization
from tests.api.conftest import PASSWORD, login


@pytest.fixture
def org(engine, provider):
    """Rachid manages Fatima, who manages Mehdi. Old is deactivated. Karim is HR, Nadia admin,
    Omar manager. Other Co. has its own HR user and an employee."""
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
                department_id=ids[dept] if dept else None,
                manager_id=ids[manager] if manager else None,
                hire_date=date(2020, 1, 1),
                status=status,
            )
            s.add(emp)
            s.flush()
            ids[first] = emp.id

        atlas, other = Organization(name="Atlas"), Organization(name="Other Co")
        s.add_all([atlas, other])
        s.flush()
        for o, name in ((atlas, "Opérations"), (atlas, "Vide"), (other, "Secret")):
            d = Department(organization_id=o.id, name=name)
            s.add(d)
            s.flush()
            ids[name] = d.id

        person(atlas, "Rachid", login="manager", roles=("manager",), dept="Opérations")
        person(atlas, "Fatima", login="employee", dept="Opérations", manager="Rachid")
        person(atlas, "Mehdi", dept="Opérations", manager="Fatima")
        person(atlas, "Old", dept="Vide", status="deactivated")
        person(atlas, "Karim", login="hr", roles=("hr",))
        person(atlas, "Nadia", login="admin", roles=("admin",))
        person(atlas, "Omar", login="finance", roles=("finance",))
        person(other, "Outsider", login="outsider", roles=("hr",), dept="Secret")
    return ids


def as_(client, who):
    assert login(client, email=f"{who}@atlas.example").status_code == 204
    return client


def body(**over):
    return {
        "first_name": "Ghita",
        "last_name": "Sqalli",
        "job_title": "Acheteuse",
        "department_id": None,
        "manager_id": None,
        "hire_date": "2026-01-05",
        **over,
    }


def audit_entries(engine, action):
    with Session(engine) as s:
        return list(s.scalars(select(AuditLog).where(AuditLog.action == action)))


# --- AC1: departments ---


def test_hr_creates_renames_and_archives_a_department(client, org, engine):
    as_(client, "hr")
    created = client.post("/departments", json={"name": " Logistique "})
    assert created.status_code == 201
    dept = created.json()
    assert (dept["name"], dept["archived"]) == ("Logistique", False)

    renamed = client.put(f"/departments/{dept['id']}", json={"name": "Supply chain"})
    assert renamed.json()["name"] == "Supply chain"

    archived = client.post(f"/departments/{dept['id']}/archive")
    assert archived.json()["archived"] is True
    names = [d["name"] for d in client.get("/departments").json()]
    assert "Supply chain" not in names
    all_names = [d["name"] for d in client.get("/departments?include_archived=true").json()]
    assert "Supply chain" in all_names


def test_department_names_are_unique_in_the_organization(client, org):
    as_(client, "hr")
    response = client.post("/departments", json={"name": "Opérations"})
    assert (response.status_code, response.json()) == (409, {"error": "department_exists"})
    assert client.post("/departments", json={"name": "Secret"}).status_code == 201  # other org's


def test_a_department_with_active_employees_cannot_be_archived(client, org):
    as_(client, "hr")
    response = client.post(f"/departments/{org['Opérations']}/archive")
    assert (response.status_code, response.json()) == (409, {"error": "department_not_empty"})
    # Only a deactivated employee left: archiving is allowed
    assert client.post(f"/departments/{org['Vide']}/archive").json()["archived"] is True


def test_an_archived_department_cannot_receive_new_employees(client, org):
    as_(client, "hr")
    client.post(f"/departments/{org['Vide']}/archive")
    response = client.post("/employees", json=body(department_id=str(org["Vide"])))
    assert (response.status_code, response.json()) == (422, {"error": "invalid_department"})


# --- AC2: employees ---


def test_hr_creates_an_employee_without_an_account(client, org):
    as_(client, "hr")
    response = client.post(
        "/employees",
        json=body(department_id=str(org["Opérations"]), manager_id=str(org["Rachid"])),
    )
    assert response.status_code == 201
    created = response.json()
    assert created["email"] is None
    assert created["status"] == "active"
    assert created["manager_id"] == str(org["Rachid"])
    assert any(e["id"] == created["id"] for e in client.get("/employees").json())


def test_hr_creates_an_employee_with_an_invited_account(client, org, engine):
    as_(client, "hr")
    response = client.post("/employees", json=body(email="ghita@atlas.example"))
    assert response.status_code == 201
    assert response.json()["email"] == "ghita@atlas.example"
    with Session(engine) as s:
        user = s.scalar(select(User).where(User.email == "ghita@atlas.example"))
        assert (user.status, user.auth_user_id) == ("invited", None)
        roles = s.scalars(select(RoleAssignment.role).where(RoleAssignment.user_id == user.id))
        assert list(roles) == ["employee"]


def test_an_email_already_used_is_refused(client, org):
    as_(client, "hr")
    response = client.post("/employees", json=body(email="EMPLOYEE@atlas.example"))
    assert (response.status_code, response.json()) == (409, {"error": "email_taken"})


def test_hr_edits_name_job_title_department_and_hire_date(client, org):
    as_(client, "hr")
    response = client.put(
        f"/employees/{org['Mehdi']}",
        json=body(
            first_name="Mehdi",
            last_name="Kettani",
            job_title="Chef d'équipe",
            department_id=str(org["Vide"]),
            manager_id=str(org["Fatima"]),
            hire_date="2019-06-01",
        ),
    )
    assert response.status_code == 200
    edited = response.json()
    assert (edited["last_name"], edited["job_title"], edited["hire_date"]) == (
        "Kettani",
        "Chef d'équipe",
        "2019-06-01",
    )
    assert edited["department_id"] == str(org["Vide"])


def test_admin_can_also_manage_people(client, org):
    as_(client, "admin")
    assert client.post("/employees", json=body()).status_code == 201
    assert client.post("/departments", json={"name": "Juridique"}).status_code == 201


# --- AC3: manager rules ---


def test_br_gen_01_manager_must_be_in_the_same_organization(client, org):
    as_(client, "hr")
    response = client.put(f"/employees/{org['Mehdi']}", json=body(manager_id=str(org["Outsider"])))
    assert (response.status_code, response.json()) == (422, {"error": "invalid_manager"})


def test_manager_must_be_active(client, org):
    as_(client, "hr")
    response = client.post("/employees", json=body(manager_id=str(org["Old"])))
    assert (response.status_code, response.json()) == (422, {"error": "invalid_manager"})


def test_an_employee_cannot_manage_themselves(client, org):
    as_(client, "hr")
    response = client.put(f"/employees/{org['Mehdi']}", json=body(manager_id=str(org["Mehdi"])))
    assert (response.status_code, response.json()) == (422, {"error": "manager_is_self"})


def test_a_manager_change_cannot_create_a_management_loop(client, org):
    as_(client, "hr")
    # Rachid -> Fatima -> Mehdi: Rachid reporting to Mehdi would close the loop
    response = client.put(f"/employees/{org['Rachid']}", json=body(manager_id=str(org["Mehdi"])))
    assert (response.status_code, response.json()) == (422, {"error": "management_loop"})


# --- AC4: audit ---


def test_br_gen_02_every_change_is_audited_with_old_and_new_values(client, org, engine):
    as_(client, "hr")
    dept = client.post("/departments", json={"name": "Logistique"}).json()
    client.put(f"/departments/{dept['id']}", json={"name": "Supply"})
    client.post(f"/departments/{dept['id']}/archive")
    created = client.post("/employees", json=body()).json()
    client.put(f"/employees/{created['id']}", json=body(job_title="Acheteuse senior"))

    [renamed] = audit_entries(engine, "department.renamed")
    assert (renamed.old_value, renamed.new_value) == ({"name": "Logistique"}, {"name": "Supply"})
    assert len(audit_entries(engine, "department.created")) == 1
    assert len(audit_entries(engine, "department.archived")) == 1
    assert audit_entries(engine, "employee.created")[0].new_value["last_name"] == "Sqalli"
    [changed] = audit_entries(engine, "employee.changed")
    assert changed.old_value == {"job_title": "Acheteuse"}
    assert changed.new_value == {"job_title": "Acheteuse senior"}


# --- AC5 and BR-GEN-01: access ---


@pytest.mark.parametrize("who", ["employee", "manager", "finance"])
def test_non_hr_users_cannot_modify_employee_records(client, org, who):
    as_(client, who)
    calls = [
        client.get("/employees"),
        client.post("/employees", json=body()),
        client.put(f"/employees/{org['Mehdi']}", json=body()),
        client.get("/departments"),
        client.post("/departments", json={"name": "X"}),
        client.put(f"/departments/{org['Vide']}", json={"name": "X"}),
        client.post(f"/departments/{org['Vide']}/archive"),
    ]
    assert [r.status_code for r in calls] == [403] * len(calls)


def test_br_gen_01_another_organizations_records_are_not_found(client, org):
    as_(client, "outsider")
    assert client.put(f"/employees/{org['Mehdi']}", json=body()).status_code == 404
    assert client.put(f"/departments/{org['Vide']}", json={"name": "X"}).status_code == 404
    assert client.post(f"/departments/{org['Vide']}/archive").status_code == 404
    people = [e["first_name"] for e in client.get("/employees").json()]
    assert people == ["Outsider"]
    assert [d["name"] for d in client.get("/departments").json()] == ["Secret"]
