"""Deletes supporting documents 12 months after the leave ends, for every organization (RUK-52,
decision 0006). Safe to run again.

Schedule it on the 1st of each month. From backend/:
    uv run --env-file ../.env python -m scripts.purge_documents
"""

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app import models as _models  # noqa: F401  (registers every table before the first query)
from app.core.config import load_settings
from app.core.database import make_engine
from app.modules.leave import service as leave
from app.modules.organizations.models import Organization


def run(engine: Engine) -> int:
    with Session(engine) as session:
        org_ids = session.scalars(select(Organization.id)).all()
    total = 0
    for org_id in org_ids:
        with Session(engine) as session:
            total += leave.purge_documents(session, org_id)
    return total


if __name__ == "__main__":
    print(f"{run(make_engine(load_settings().database_url))} documents deleted.")
