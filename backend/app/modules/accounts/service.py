"""Account lifecycle: invitations, password resets, roles and deactivation (RUK-22 to RUK-27).

Its own module because these actions span login accounts, employee records and pending requests.
"""

import hashlib
import logging
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import DomainError, Forbidden
from app.core.mail import Mailer, MailError
from app.modules.accounts import repository
from app.modules.accounts.models import AccountLink
from app.modules.accounts.schemas import Invitation, InviteIn
from app.modules.audit import service as audit
from app.modules.auth import service as auth
from app.modules.auth.models import User
from app.modules.auth.provider import SupabaseAuth, Tokens
from app.modules.auth.service import CurrentUser
from app.modules.employees import service as employees
from app.modules.employees.models import Employee
from app.modules.employees.service import Actor, EmployeeNotFound
from app.modules.leave import service as leave
from app.modules.organizations import service as organizations

logger = logging.getLogger(__name__)

LIFETIME = {"invitation": timedelta(days=7), "password_reset": timedelta(hours=1)}
PAGE = {"invitation": "invitation", "password_reset": "reset-password"}

PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_BYTES = 72  # bcrypt, used by the auth provider, reads no further

# What HR may assign, and the only people HR may deactivate (roles-and-permissions.md)
HR_ROLES = frozenset({"employee", "manager"})


class AlreadyActive(DomainError):
    status_code = 409
    code = "already_active"


class AccountDeactivated(DomainError):
    status_code = 409
    code = "account_deactivated"


class EmailOutsideDomain(DomainError):
    """A warning: the caller may confirm and send again."""

    status_code = 409
    code = "email_outside_domain"


class NoAccount(DomainError):
    status_code = 409
    code = "no_account"


class LastAdmin(DomainError):
    status_code = 409
    code = "last_admin"


class LinkInvalid(DomainError):
    status_code = 410
    code = "link_invalid"


class WeakPassword(DomainError):
    status_code = 422
    code = "weak_password"


# --- Shared ---


def _target(
    session: Session, current_user: CurrentUser, employee_id: uuid.UUID
) -> tuple[Actor, Employee, User | None]:
    """The caller (HR or Admin only) and the person they act on."""
    actor = employees.get_actor(session, current_user)
    actor.require_any("hr", "admin")
    employee = employees.get_employee(session, actor.organization_id, employee_id)
    if employee is None:
        raise EmployeeNotFound
    user = (
        auth.get_user(session, actor.organization_id, employee.user_id)
        if employee.user_id
        else None
    )
    return actor, employee, user


def _audit(session, organization_id, actor_user_id, action, entity, *, old=None, new=None) -> None:
    audit.record(
        session,
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity.__tablename__,
        entity_id=entity.id,
        old=old,
        new=new,
    )


def _check_may_change_roles(actor: Actor, old: set[str], new: set[str]) -> None:
    if not actor.has_any("admin") and not (old ^ new) <= HR_ROLES:
        raise Forbidden


def _check_not_last_admin(session: Session, user: User) -> None:
    """Call before user stops being an active admin. The admin rows stay locked until commit, so
    two admins can't remove each other at the same time."""
    org_id = user.organization_id
    admins = employees.lock_users_with_role(session, org_id, "admin")
    if user.id not in admins or user.status != "active":
        return
    others = auth.get_users(session, org_id, admins - {user.id})
    if not any(u.status == "active" for u in others.values()):
        raise LastAdmin


def _hash(token: str) -> str:
    # The token is 256 random bits, so a fast hash is enough
    return hashlib.sha256(token.encode()).hexdigest()


def _create_link(
    session: Session, settings: Settings, user: User, purpose: str
) -> tuple[AccountLink, str]:
    """A new link, replacing any the person still had."""
    now = datetime.now(UTC)
    repository.expire_open_links(session, user.organization_id, user.id, now)
    token = secrets.token_urlsafe(32)
    link = AccountLink(
        organization_id=user.organization_id,
        user_id=user.id,
        purpose=purpose,
        token_hash=_hash(token),
        expires_at=now + LIFETIME[purpose],
    )
    session.add(link)
    # In the fragment: browsers never send it to a server, so it stays out of access logs
    return link, f"{settings.app_url}/{PAGE[purpose]}#{token}"


def _open_link(session: Session, purpose: str, token: str) -> tuple[AccountLink, User]:
    link = repository.get_open_link(session, purpose, _hash(token), datetime.now(UTC))
    user = auth.get_user(session, link.organization_id, link.user_id) if link else None
    expected = "invited" if purpose == "invitation" else "active"
    if link is None or user is None or user.status != expected:
        raise LinkInvalid
    return link, user


def _check_password(password: str) -> None:
    if len(password) < PASSWORD_MIN_LENGTH or len(password.encode()) > PASSWORD_MAX_BYTES:
        raise WeakPassword


def check_link(session: Session, purpose: str, token: str) -> str:
    """The email the link was made for. Raises LinkInvalid when it is unknown, expired or used."""
    return _open_link(session, purpose, token)[1].email


# --- Invitations (RUK-22, RUK-23) ---

INVITATION_SUBJECT = "Votre invitation à Rukhsaty"
INVITATION_BODY = """Bonjour {name},

{organization} vous invite à utiliser Rukhsaty pour gérer vos congés.

Choisissez votre mot de passe pour activer votre compte :
{link}

Ce lien est personnel, valable 7 jours et utilisable une seule fois.
"""


def invite(
    session: Session,
    settings: Settings,
    mailer: Mailer,
    current_user: CurrentUser,
    employee_id: uuid.UUID,
    body: InviteIn,
) -> Invitation:
    """Invites an employee, or sends a new invitation that replaces the previous one."""
    actor, employee, user = _target(session, current_user, employee_id)
    org_id = actor.organization_id
    email = body.email.lower()
    roles: set[str] = set(body.roles)
    old_roles = employees.get_roles(session, org_id, user.id) if user else set()
    _check_may_change_roles(actor, old_roles, roles)
    if user and user.status == "active":
        raise AlreadyActive
    if employee.status != "active" or (user and user.status == "deactivated"):
        raise AccountDeactivated

    organization = organizations.get_organization(session, org_id)
    domains = {d.lower() for d in organization.email_domains}
    if domains and email.split("@")[1] not in domains and not body.confirm_outside_domain:
        raise EmailOutsideDomain

    if user is None:
        user = auth.create_invited_user(session, org_id, email)
        employee.user_id = user.id
    elif user.email.lower() != email:
        auth.change_email(session, user, email)
    employees.set_roles(session, org_id, user.id, roles)
    link, url = _create_link(session, settings, user, "invitation")
    _audit(
        session,
        org_id,
        current_user.user_id,
        "user.invited",
        user,
        old={"roles": sorted(old_roles)} if old_roles else None,
        new={"email": email, "roles": sorted(roles), "expires_at": link.expires_at},
    )
    session.commit()

    text = INVITATION_BODY.format(
        name=employee.first_name, organization=organization.name, link=url
    )
    try:
        mailer.send(email, INVITATION_SUBJECT, text)
        sent = True
    except MailError:
        logger.exception("Invitation email not sent")
        sent = False  # the inviter can still copy the link
    return Invitation(link=url, email_sent=sent, expires_at=link.expires_at)


def accept_invitation(
    session: Session, provider: SupabaseAuth, token: str, password: str
) -> Tokens | None:
    """Sets the password, activates the account and logs the person in (None if only that last
    step failed: the account is ready, they log in themselves)."""
    link, user = _open_link(session, "invitation", token)
    _check_password(password)
    user.auth_user_id = auth.create_login(provider, user, password)
    user.status = "active"
    link.used_at = datetime.now(UTC)
    _audit(
        session,
        user.organization_id,
        user.id,
        "user.activated",
        user,
        old={"status": "invited"},
        new={"status": "active"},
    )
    session.commit()
    return auth.sign_in_quietly(provider, user.email, password)


# --- Password reset (RUK-24) ---

RESET_SUBJECT = "Réinitialiser votre mot de passe Rukhsaty"
RESET_BODY = """Bonjour,

Vous avez demandé un nouveau mot de passe. Choisissez-le ici :
{link}

Ce lien est valable 1 heure et utilisable une seule fois.
Si vous n'avez rien demandé, ignorez cet e-mail : votre mot de passe ne change pas.
"""


def send_password_reset(session: Session, settings: Settings, mailer: Mailer, email: str) -> None:
    """Runs after the response is sent, so neither its content nor its timing tells whether the
    account exists."""
    user = auth.get_user_by_email(session, email.strip())
    if user is None or user.status != "active" or user.auth_user_id is None:
        return
    _, url = _create_link(session, settings, user, "password_reset")
    session.commit()
    try:
        mailer.send(user.email, RESET_SUBJECT, RESET_BODY.format(link=url))
    except MailError:
        logger.exception("Password reset email not sent")


def reset_password(session: Session, provider: SupabaseAuth, token: str, password: str) -> None:
    link, user = _open_link(session, "password_reset", token)
    _check_password(password)
    auth.change_password(provider, user, password)
    auth.end_sessions(user)
    link.used_at = datetime.now(UTC)
    _audit(session, user.organization_id, user.id, "user.password_reset", user)
    session.commit()


# --- Roles (RUK-26) ---


def change_roles(
    session: Session, current_user: CurrentUser, employee_id: uuid.UUID, roles: set[str]
) -> None:
    actor, _, user = _target(session, current_user, employee_id)
    if user is None:
        raise NoAccount
    old = employees.get_roles(session, actor.organization_id, user.id)
    _check_may_change_roles(actor, old, roles)
    if old == roles:
        return
    if "admin" in old - roles:
        _check_not_last_admin(session, user)
    employees.set_roles(session, actor.organization_id, user.id, roles)
    _audit(
        session,
        actor.organization_id,
        current_user.user_id,
        "user.roles_changed",
        user,
        old={"roles": sorted(old)},
        new={"roles": sorted(roles)},
    )
    session.commit()


# --- Deactivation (RUK-27) ---


def _check_may_deactivate(session: Session, actor: Actor, user: User | None) -> None:
    roles = employees.get_roles(session, actor.organization_id, user.id) if user else set()
    if not actor.has_any("admin") and not roles <= HR_ROLES:
        raise Forbidden


def _set_status(session, current_user, entity, status, action) -> None:
    if entity.status == status:
        return
    old, entity.status = entity.status, status
    _audit(
        session,
        entity.organization_id,
        current_user.user_id,
        f"{entity.__tablename__}.{action}",
        entity,
        old={"status": old},
        new={"status": status},
    )


def deactivate(session: Session, current_user: CurrentUser, employee_id: uuid.UUID) -> None:
    actor, employee, user = _target(session, current_user, employee_id)
    _check_may_deactivate(session, actor, user)
    if user:
        _check_not_last_admin(session, user)
        auth.end_sessions(user)
        repository.expire_open_links(session, actor.organization_id, user.id, datetime.now(UTC))
        _set_status(session, current_user, user, "deactivated", "deactivated")
    _set_status(session, current_user, employee, "deactivated", "deactivated")
    leave.reroute_pending(session, current_user, employee)  # BR-GEN-07
    session.commit()


def reactivate(session: Session, current_user: CurrentUser, employee_id: uuid.UUID) -> None:
    actor, employee, user = _target(session, current_user, employee_id)
    _check_may_deactivate(session, actor, user)
    if user and user.status == "deactivated":
        # Someone who never accepted their invitation goes back to needing one
        status = "active" if user.auth_user_id else "invited"
        _set_status(session, current_user, user, status, "reactivated")
    _set_status(session, current_user, employee, "active", "reactivated")
    session.commit()
