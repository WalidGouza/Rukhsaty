from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.router import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.employees import service
from app.modules.employees.schemas import Profile

router = APIRouter(tags=["employees"])


@router.get("/me")
def my_profile(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
) -> Profile:
    return service.get_my_profile(db, current_user)
