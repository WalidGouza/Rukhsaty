"""Synthetic demo data: one organization, departments, ~20 employees, one demo user per role,
and leave settings, balances and requests.

Run from backend/:  uv run --env-file ../.env python -m scripts.seed
Every name and email here is invented. Emails use the reserved .example domain.
Demo logins are created at the auth provider with the password from DEMO_PASSWORD (never in code).
"""

import os
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import load_settings
from app.core.database import make_engine
from app.modules.audit import service as audit
from app.modules.auth.models import User
from app.modules.auth.provider import EmailAlreadyRegistered, SupabaseAuth
from app.modules.employees import service as employees
from app.modules.employees.models import Department, Employee, RoleAssignment
from app.modules.leave.models import LeaveBalanceEntry, LeaveRequest, LeaveType
from app.modules.leave.service import count_working_days
from app.modules.organizations.models import Organization, PublicHoliday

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

JOB_TITLES = {
    "Youssef": "Directeur général",
    "Nadia": "Responsable administrative",
    "Meryem": "Directrice des ressources humaines",
    "Karim": "Chargé RH",
    "Imane": "Assistante RH",
    "Omar": "Directeur financier",
    "Salma": "Comptable",
    "Hamza": "Contrôleur de gestion",
    "Rachid": "Responsable des opérations",
    "Fatima Zahra": "Cheffe de projet",
    "Mehdi": "Technicien",
    "Laila": "Coordinatrice logistique",
    "Anas": "Technicien",
    "Zineb": "Planificatrice",
    "Ayoub": "Technicien",
    "Sara": "Cheffe d'équipe",
    "Hicham": "Technicien",
    "Ghita": "Acheteuse",
    "Reda": "Magasinier",
    "Asmae": "Assistante opérations",
}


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
            job_title=JOB_TITLES.get(first),
            department_id=departments[department].id,
            manager_id=employees[manager_index].id if manager_index is not None else None,
            hire_date=hired,
            status="active",
        )
        session.add(employee)
        session.flush()
        employees.append(employee)
    return True


# Default leave types. Placeholder values to verify (open questions Q1-Q4, Q7): HR edits them.
LEAVE_TYPES = [
    # name, uses balance, accrual days/month, half days, requires document, fixed days, backdating
    ("Congé annuel", True, Decimal("1.5"), True, False, None, 0),
    ("Congé maladie", False, None, True, True, None, 3),
    ("Congé sans solde", False, None, True, False, None, 0),
    ("Congé exceptionnel", False, None, False, False, Decimal(4), 0),
]
ANNUAL = "Congé annuel"
OPENING_DAYS = Decimal(18)  # 1.5 days x 12 months, until monthly accrual exists (RUK-32)

_ESTIMATED = " (date estimée, à vérifier)"  # Islamic holidays follow the lunar calendar (Q10)
_FIXED = [
    ("01-01", "Nouvel an"),
    ("01-11", "Manifeste de l'indépendance"),
    ("01-14", "Nouvel an amazigh"),
    ("05-01", "Fête du travail"),
    ("07-30", "Fête du Trône"),
    ("08-14", "Allégeance Oued Eddahab"),
    ("08-20", "Révolution du Roi et du peuple"),
    ("08-21", "Fête de la jeunesse"),
    ("10-31", "Fête de l'unité"),
    ("11-06", "Marche verte"),
    ("11-18", "Fête de l'indépendance"),
]
_ISLAMIC = {
    2026: [
        ("03-20", "Aïd al-Fitr"),
        ("03-21", "Aïd al-Fitr"),
        ("05-27", "Aïd al-Adha"),
        ("05-28", "Aïd al-Adha"),
        ("06-16", "1er Moharram"),
        ("08-25", "Aïd al-Mawlid"),
        ("08-26", "Aïd al-Mawlid"),
    ],
    2027: [
        ("03-10", "Aïd al-Fitr"),
        ("03-11", "Aïd al-Fitr"),
        ("05-17", "Aïd al-Adha"),
        ("05-18", "Aïd al-Adha"),
        ("06-06", "1er Moharram"),
        ("08-15", "Aïd al-Mawlid"),
        ("08-16", "Aïd al-Mawlid"),
    ],
}
HOLIDAYS = [
    (date.fromisoformat(f"{year}-{day}"), name) for year in (2026, 2027) for day, name in _FIXED
] + [
    (date.fromisoformat(f"{year}-{day}"), name + _ESTIMATED)
    for year, days in _ISLAMIC.items()
    for day, name in days
]

# Demo requests: (first name, weeks after next Monday, length in days, status)
DEMO_REQUESTS = [
    ("Fatima Zahra", 1, 5, "SUBMITTED"),
    ("Mehdi", 1, 2, "APPROVED"),
    ("Laila", 2, 2, "SUBMITTED"),
    ("Fatima Zahra", -2, 2, "APPROVED"),
]


def seed_leave(session: Session, today: date | None = None) -> bool:
    """Leave settings, opening balances and a few requests for the demo organization.
    Returns False, changing nothing, if leave types already exist."""
    org = session.scalar(select(Organization).where(Organization.name == ORGANIZATION_NAME))
    if org is None or session.scalar(select(LeaveType).where(LeaveType.organization_id == org.id)):
        return False

    org.settings = {**org.settings, "weekly_rest_days": [6, 7]}
    session.add_all(
        PublicHoliday(organization_id=org.id, holiday_date=day, name=name) for day, name in HOLIDAYS
    )
    types = {}
    for name, uses_balance, accrual, halves, document, fixed, backdating in LEAVE_TYPES:
        types[name] = LeaveType(
            organization_id=org.id,
            name=name,
            uses_balance=uses_balance,
            accrual_days_per_month=accrual,
            half_days_allowed=halves,
            requires_document=document,
            fixed_days_per_event=fixed,
            backdating_limit_days=backdating,
        )
    session.add_all(types.values())
    session.flush()

    staff = session.scalars(select(Employee).where(Employee.organization_id == org.id)).all()
    session.add_all(
        LeaveBalanceEntry(
            organization_id=org.id,
            employee_id=employee.id,
            leave_type_id=types[ANNUAL].id,
            period=year,
            kind="opening",
            days=OPENING_DAYS,
            reason="Solde d'ouverture (démo)",
        )
        for employee in staff
        for year in (2026, 2027)
    )

    today = today or date.today()
    next_monday = today + timedelta(days=7 - today.weekday())
    holidays = {day for day, _ in HOLIDAYS}
    by_name = {e.first_name: e for e in staff}
    for first_name, weeks, length, status in DEMO_REQUESTS:
        employee = by_name[first_name]
        start = next_monday + timedelta(weeks=weeks)
        end = start + timedelta(days=length - 1)
        approver = employees.find_approver(session, employee)
        request = LeaveRequest(
            organization_id=org.id,
            employee_id=employee.id,
            leave_type_id=types[ANNUAL].id,
            start_date=start,
            end_date=end,
            working_days=count_working_days(
                start,
                end,
                start_half=False,
                end_half=False,
                rest_days=frozenset({6, 7}),
                holidays=holidays,
            ),
            status=status,
            approver_employee_id=approver.id if approver else None,
        )
        session.add(request)
        session.flush()
        steps = [("submit", "DRAFT", "SUBMITTED", employee.user_id)]
        if status == "APPROVED":
            request.decided_by_user_id = approver.user_id if approver else None
            request.decided_at = datetime.now(UTC)
            steps.append(("approve", "SUBMITTED", "APPROVED", request.decided_by_user_id))
        for action, old, new, actor in steps:
            audit.record(
                session,
                organization_id=org.id,
                actor_user_id=actor,
                action=f"leave_request.{action}",
                entity_type="leave_request",
                entity_id=request.id,
                old={"status": old},
                new={"status": new, "working_days": request.working_days, "comment": None},
            )
    session.flush()
    return True


def fill_job_titles(session: Session) -> int:
    """Gives demo employees seeded before job titles existed their title. Returns how many."""
    org = session.scalar(select(Organization).where(Organization.name == ORGANIZATION_NAME))
    if org is None:
        return 0
    staff = session.scalars(
        select(Employee).where(Employee.organization_id == org.id, Employee.job_title.is_(None))
    ).all()
    for employee in staff:
        employee.job_title = JOB_TITLES.get(employee.first_name)
    session.flush()
    return len(staff)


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
        print("Leave data created." if seed_leave(session) else "Leave data already present.")
        fill_job_titles(session)
        if not password:
            print("DEMO_PASSWORD is not set: demo accounts have no login. Set it in .env.")
            return
        provider = SupabaseAuth(settings.auth_url, settings.auth_jwt_secret)
        print(f"Demo logins created: {ensure_demo_logins(session, provider, password)}.")


if __name__ == "__main__":
    main()
