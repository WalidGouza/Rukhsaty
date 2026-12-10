import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.accounts.models import AccountLink


def get_open_link(
    session: Session, purpose: str, token_hash: str, now: datetime
) -> AccountLink | None:
    """The usable link, locked so two requests can't both use it. The holder of the token has
    no session yet, so this lookup is not scoped to an organization."""
    return session.scalar(
        select(AccountLink)
        .where(
            AccountLink.purpose == purpose,
            AccountLink.token_hash == token_hash,
            AccountLink.used_at.is_(None),
            AccountLink.expires_at > now,
        )
        .with_for_update()
    )


def expire_open_links(
    session: Session, organization_id: uuid.UUID, user_id: uuid.UUID, now: datetime
) -> None:
    session.execute(
        update(AccountLink)
        .where(
            AccountLink.organization_id == organization_id,
            AccountLink.user_id == user_id,
            AccountLink.used_at.is_(None),
            AccountLink.expires_at > now,
        )
        .values(expires_at=now)
    )
