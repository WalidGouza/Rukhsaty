"""Synthetic demo data: one organization, departments, ~20 employees and one demo user per role.

Run from backend/:  uv run python -m scripts.seed   (or in Docker: docker compose exec api python -m scripts.seed)
Every name and email here is invented. Emails use the reserved .example domain.
Demo logins are created at the auth provider with the password from DEMO_PASSWORD (never in code).
"""

import os
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import load_settings
from app.core.database import make_engine
from app.modules.auth.models import User
from app.modules.auth.provider import EmailAlreadyRegistered, SupabaseAuth
from app.modules.employees.models import Department, Employee, RoleAssignment
from app.modules.organizations.models import Organization

ORGANIZATION_NAME = "Atlas Demo SARL"
EMAIL_DOMAIN = "atlas-demo.example"
DEPARTMENTS = ("Direction", "Ressources humaines", "Finance", "Opérations")

# Demo login → roles. Everyone is also an employee.
DEMO_ROLES = {
    "admin": ("employee", "admin"),
    "hr": ("employee", "hr"),
    "finance": ("employee", "finance"),
    "manager": ("employee", "manager"),
    "employee": ("employee",),
}

# (first name, last name, department, manager's index in this list, hire date, demo login)
EMPLOYEES = [
    ("Youssef", "Alaoui", "Direction", None, date(2015, 3, 2), None),
    ("Nadia", "El Fassi", "Direction", 0, date(2018, 9, 17), "admin"),
    ("Meryem", "Tazi", "Ressources humaines", 0, date(2016, 1, 11), None),
    ("Karim", "Berrada", "Ressources humaines", 2, date(2019, 6, 3), "hr"),
    ("Imane", "Chraibi", "Ressources humaines", 2, date(2022, 2, 14), None),
    ("Omar", "Benjelloun", "Finance", 0, date(2016, 5, 23), None),
    ("Salma", "Idrissi", "Finance", 5, date(2020, 10, 5), "finance"),
    ("Hamza", "Lahlou", "Finance", 5, date(2023, 4, 17), None),
    ("Rachid", "Amrani", "Opérations", 0, date(2017, 7, 1), "manager"),
    ("Fatima Zahra", "Ouazzani", "Opérations", 8, date(2021, 3, 8), "employee"),
    ("Mehdi", "Kettani", "Opérations", 8, date(2019, 11, 25), None),
    ("Laila", "Bennis", "Opérations", 8, date(2020, 1, 13), None),
    ("Anas", "Sefrioui", "Opérations", 8, date(2022, 9, 19), None),
    ("Zineb", "Hajji", "Opérations", 8, date(2021, 6, 7), None),
    ("Ayoub", "Naciri", "Opérations", 8, date(2023, 1, 9), None),
    ("Sara", "Mouline", "Opérations", 8, date(2018, 4, 16), None),
    ("Hicham", "Filali", "Opérations", 8, date(2024, 2, 5), None),
    ("Ghita", "Sqalli", "Opérations", 8, date(2022, 12, 12), None),
    ("Reda", "Benkirane", "Opérations", 8, date(2020, 8, 24), None),
    ("Asmae", "Jaidi", "Opérations", 8, date(2024, 5, 20), None),
]


def seed(session: Session) -> bool:
    """Insert the demo data. Returns False, changing nothing, if it is already there."""
    if session.scalar(select(Organization).where(Organization.name == ORGANIZATION_NAME)):
        return False

    org = Organization(name=ORGANIZATION_NAME, email_domains=[EMAIL_DOMAIN])
    session.add(org)
    session.flush()

    departments = {name: Department(organization_id=org.id, name=name) for name in DEPARTMENTS}
    session.add_all(departments.values())
    session.flush()

    employees: list[Employee] = []
    for first, last, department, manager_index, hired, login in EMPLOYEES:
        user = None
        if login:
            user = User(organization_id=org.id, email=f"{login}@{EMAIL_DOMAIN}", status="active")
            session.add(user)
            session.flush()
            session.add_all(
                RoleAssignment(organization_id=org.id, user_id=user.id, role=role)
                for role in DEMO_ROLES[login]
            )
        employee = Employee(
            organization_id=org.id,
            user_id=user.id if user else None,
            first_name=first,
            last_name=last,
            department_id=departments[department].id,
            manager_id=employees[manager_index].id if manager_index is not None else None,
            hire_date=hired,
            status="active",
        )
        session.add(employee)
        session.flush()
        employees.append(employee)
    return True


def ensure_demo_logins(session: Session, provider: SupabaseAuth, password: str) -> int:
    """Gives every demo user without a login an account at the auth provider. Returns how many."""
    demo_emails = [f"{login}@{EMAIL_DOMAIN}" for login in DEMO_ROLES]
    users = session.scalars(
        select(User).where(User.email.in_(demo_emails), User.auth_user_id.is_(None))
    ).all()
    for user in users:
        try:
            user.auth_user_id = provider.admin_create_user(user.email, password)
        except EmailAlreadyRegistered:
            # Account kept from an earlier run: find its id by signing in once
            tokens = provider.password_sign_in(user.email, password)
            provider.sign_out(tokens.access_token)
            user.auth_user_id = tokens.user_id
    session.flush()
    return len(users)


def main() -> None:
    settings = load_settings()
    engine = make_engine(settings.database_url)
    password = os.environ.get("DEMO_PASSWORD", "")
    with Session(engine) as session, session.begin():
        created = seed(session)
        print("Demo data created." if created else "Demo data already present.")
        if not password:
            print("DEMO_PASSWORD is not set: demo accounts have no login. Set it in .env.")
            return
        provider = SupabaseAuth(settings.auth_url, settings.auth_jwt_secret)
        print(f"Demo logins created: {ensure_demo_logins(session, provider, password)}.")


if __name__ == "__main__":
    main()
