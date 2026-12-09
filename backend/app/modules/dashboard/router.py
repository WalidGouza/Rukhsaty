import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.router import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.dashboard import service
from app.modules.dashboard.schemas import MyView, OrganizationView, TeamView

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

Db = Annotated[Session, Depends(get_db)]
Caller = Annotated[CurrentUser, Depends(get_current_user)]
From = Annotated[date | None, Query(alias="from")]
To = Annotated[date | None, Query(alias="to")]


@router.get("/me")
def my_view(db: Db, caller: Caller, start: From = None, end: To = None) -> MyView:
    return service.my_view(db, caller, start, end)


@router.get("/team")
def team_view(db: Db, caller: Caller, start: From = None, end: To = None) -> TeamView:
    return service.team_view(db, caller, start, end)


@router.get("/organization")
def organization_view(
    db: Db,
    caller: Caller,
    start: From = None,
    end: To = None,
    department_id: uuid.UUID | None = None,
    manager_id: uuid.UUID | None = None,
    include_deactivated: bool = False,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> OrganizationView:
    return service.organization_view(
        db,
        caller,
        start,
        end,
        department_id=department_id,
        manager_id=manager_id,
        include_deactivated=include_deactivated,
        query=q,
    )
