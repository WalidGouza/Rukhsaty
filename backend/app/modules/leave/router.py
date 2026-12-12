import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi import Request as HttpRequest
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import DomainError
from app.modules.auth.router import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.leave import service
from app.modules.leave.models import REQUEST_STATUSES
from app.modules.leave.schemas import (
    AccrualIn,
    AccrualResult,
    AdjustmentIn,
    ApprovedItem,
    Balance,
    DecisionIn,
    HistoryEntry,
    HrCancelIn,
    InboxItem,
    LeaveType,
    LeaveTypeIn,
    OldDays,
    OpeningBalanceIn,
    Preview,
    Register,
    Request,
    RequestIn,
)

router = APIRouter(prefix="/leave", tags=["leave"])

Db = Annotated[Session, Depends(get_db)]
Caller = Annotated[CurrentUser, Depends(get_current_user)]
Year = Annotated[int | None, Query(ge=2000, le=2100)]


# Leave types
@router.get("/types")
def list_types(db: Db, caller: Caller, include_archived: bool = False) -> list[LeaveType]:
    return [LeaveType.model_validate(t) for t in service.list_types(db, caller, include_archived)]


@router.post("/types", status_code=status.HTTP_201_CREATED)
def create_type(body: LeaveTypeIn, db: Db, caller: Caller) -> LeaveType:
    return LeaveType.model_validate(service.create_type(db, caller, body))


@router.put("/types/{type_id}")
def update_type(type_id: uuid.UUID, body: LeaveTypeIn, db: Db, caller: Caller) -> LeaveType:
    return LeaveType.model_validate(service.update_type(db, caller, type_id, body))


@router.post("/types/{type_id}/archive")
def archive_type(type_id: uuid.UUID, db: Db, caller: Caller) -> LeaveType:
    return LeaveType.model_validate(service.archive_type(db, caller, type_id))


# Balances
@router.get("/balances")
def balances(
    db: Db, caller: Caller, year: Year = None, employee_id: uuid.UUID | None = None
) -> list[Balance]:
    return service.balances(db, caller, year, employee_id)


@router.post("/balances/opening")
def set_opening_balance(body: OpeningBalanceIn, db: Db, caller: Caller) -> Balance:
    return service.set_opening_balance(db, caller, body)


@router.post("/balances/adjustments")
def adjust_balance(body: AdjustmentIn, db: Db, caller: Caller) -> Balance:
    return service.adjust_balance(db, caller, body)


@router.get("/balances/old")
def old_days(db: Db, caller: Caller) -> list[OldDays]:
    return service.old_days(db, caller)


@router.post("/accruals")
def run_accrual(body: AccrualIn, db: Db, caller: Caller) -> AccrualResult:
    month = date.fromisoformat(f"{body.month}-01")
    return AccrualResult(added=service.run_accrual(db, caller, month))


# My requests
@router.post("/requests/preview")
def preview(body: RequestIn, db: Db, caller: Caller) -> Preview:
    return Preview(working_days=service.preview(db, caller, body))


@router.get("/requests")
def list_my_requests(
    db: Db,
    caller: Caller,
    status_: Annotated[
        str | None, Query(alias="status", pattern=f"^({'|'.join(REQUEST_STATUSES)})$")
    ] = None,
    year: Year = None,
) -> list[Request]:
    return service.list_my_requests(db, caller, status_, year)


@router.post("/requests", status_code=status.HTTP_201_CREATED)
def create_draft(body: RequestIn, db: Db, caller: Caller) -> Request:
    return service.create_draft(db, caller, body)


@router.put("/requests/{request_id}")
def update_draft(request_id: uuid.UUID, body: RequestIn, db: Db, caller: Caller) -> Request:
    return service.update_draft(db, caller, request_id, body)


@router.delete("/requests/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_draft(request_id: uuid.UUID, db: Db, caller: Caller) -> None:
    service.delete_draft(db, caller, request_id)


MAX_DOCUMENT_BYTES = 5 * 1024 * 1024


class DocumentTooLarge(DomainError):
    status_code = 413
    code = "document_too_large"


async def _document(request: HttpRequest, _caller: Caller) -> bytes:
    """The raw file. Stops reading past the limit, whatever Content-Length says."""
    content = bytearray()
    async for chunk in request.stream():
        content += chunk
        if len(content) > MAX_DOCUMENT_BYTES:
            raise DocumentTooLarge
    return bytes(content)


@router.put("/requests/{request_id}/document", status_code=status.HTTP_204_NO_CONTENT)
def save_document(
    request_id: uuid.UUID, db: Db, caller: Caller, content: Annotated[bytes, Depends(_document)]
) -> None:
    service.save_document(db, caller, request_id, content)


@router.get("/requests/{request_id}/document")
def open_document(request_id: uuid.UUID, db: Db, caller: Caller) -> Response:
    content, media_type, name = service.open_document(db, caller, request_id)
    return Response(
        content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.delete("/requests/{request_id}/document", status_code=status.HTTP_204_NO_CONTENT)
def remove_document(request_id: uuid.UUID, db: Db, caller: Caller) -> None:
    service.remove_document(db, caller, request_id)


@router.post("/requests/{request_id}/submit")
def submit(request_id: uuid.UUID, db: Db, caller: Caller) -> Request:
    return service.submit(db, caller, request_id)


@router.post("/requests/{request_id}/cancel")
def cancel(request_id: uuid.UUID, db: Db, caller: Caller) -> Request:
    return service.cancel(db, caller, request_id)


@router.get("/requests/{request_id}/history")
def history(request_id: uuid.UUID, db: Db, caller: Caller) -> list[HistoryEntry]:
    return service.request_history(db, caller, request_id)


# Approvals
@router.get("/approvals")
def inbox(db: Db, caller: Caller) -> list[InboxItem]:
    return service.inbox(db, caller)


@router.post("/requests/{request_id}/approve")
def approve(request_id: uuid.UUID, body: DecisionIn, db: Db, caller: Caller) -> Request:
    return service.approve(db, caller, request_id, body.comment)


@router.post("/requests/{request_id}/reject")
def reject(request_id: uuid.UUID, body: DecisionIn, db: Db, caller: Caller) -> Request:
    return service.reject(db, caller, request_id, body.comment)


@router.get("/approved")
def list_approved(
    db: Db, caller: Caller, year: Annotated[int, Query(ge=2000, le=2100)]
) -> list[ApprovedItem]:
    return service.list_approved(db, caller, year)


@router.get("/register")
def register(db: Db, caller: Caller, year: Annotated[int, Query(ge=2000, le=2100)]) -> Register:
    return service.register(db, caller, year)


@router.post("/requests/{request_id}/hr-cancel")
def hr_cancel(request_id: uuid.UUID, body: HrCancelIn, db: Db, caller: Caller) -> Request:
    return service.hr_cancel(db, caller, request_id, body.reason)
