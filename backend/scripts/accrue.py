"""Adds the leave days earned in a month, for every organization (RUK-32). Safe to run again.

Schedule it on the 1st of each month. From backend/:
    uv run --env-file ../.env python -m scripts.accrue            (last month)
    uv run --env-file ../.env python -m scripts.accrue 2026-11    (another month)
"""

import sys
from datetime import date, timedelta

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app import models as _models  # noqa: F401  (registers every table before the first query)
from app.core.config import load_settings
from app.core.database import make_engine
from app.core.errors import DomainError
from app.modules.leave import service as leave
from app.modules.organizations import service as organizations
from app.modules.organizations.models import Organization


def run(engine: Engine, month: date | None = None) -> bool:
    """False if any organization failed; the others are still done."""
    with Session(engine) as session:
        org_ids = session.scalars(select(Organization.id)).all()
    ok = True
    for org_id in org_ids:
        with Session(engine) as session:
            today = organizations.today(session, org_id)
            target = month or today.replace(day=1) - timedelta(days=1)
            try:
                added = leave.accrue_month(session, org_id, target)
                print(f"{org_id}: {added} entries added for {target:%Y-%m}.")
            except DomainError as error:
                ok = False
                print(f"{org_id}: failed, {error.code}.", file=sys.stderr)
    return ok


if __name__ == "__main__":
    wanted = date.fromisoformat(f"{sys.argv[1]}-01") if len(sys.argv) > 1 else None
    sys.exit(0 if run(make_engine(load_settings().database_url), wanted) else 1)
