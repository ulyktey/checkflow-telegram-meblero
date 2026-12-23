"""Authenticated reviewer operations for projects and per-image assignments."""

import logging
from typing import Any
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from shared.project_store import (
    ProjectStoreError,
    add_receipt_label,
    edit_receipt_label,
    assign_media_project,
    assign_text_message_as_client_payment,
    assign_text_message_to_project,
    create_project,
    delete_project,
    delete_unassigned_media,
    delete_text_receipt,
    delete_client_payment,
    delete_unassigned_text_message,
    ignore_text_message,
    list_projects,
    list_project_receipts,
    list_unassigned_media,
    list_unassigned_text_messages,
    reassign_text_receipt_project,
    reassign_client_payment_project,
    rename_project,
    set_project_archived,
)
from shared.project_totals import get_project_summary, list_project_summaries
from shared.text_message_store import list_ignored_text_messages, restore_ignored_text_message, retry_text_analysis

router = APIRouter(prefix="/api/v1", tags=["Projects"])
logger = logging.getLogger("receipt_inbox.project_routes")


class ProjectInput(BaseModel):
    model_config = {"extra": "forbid"}
    name: str = Field(min_length=1, max_length=120)


class AssignmentInput(BaseModel):
    model_config = {"extra": "forbid"}
    project_id: int | None


class ReceiptLabelInput(BaseModel):
    model_config = {"extra": "forbid"}
    label: str = Field(min_length=1, max_length=80)


class ReceiptLabelEditInput(BaseModel):
    model_config = {"extra": "forbid"}
    label: str = Field(min_length=1, max_length=1000)
    replacement: str | None = Field(min_length=1, max_length=80)


@router.post("/project-receipts/{source_type}/{receipt_id}/labels")
async def add_receipt_label_route(source_type: str, receipt_id: int, payload: ReceiptLabelInput) -> Any:
    return await _call(add_receipt_label, "Could not add receipt label.", "result", source_type, receipt_id, payload.label)


@router.patch("/project-receipts/{source_type}/{receipt_id}/labels")
async def edit_receipt_label_route(source_type: str, receipt_id: int, payload: ReceiptLabelEditInput) -> Any:
    return await _call(edit_receipt_label, "Could not change receipt label.", "result", source_type, receipt_id, payload.label, payload.replacement)


class TextReceiptInput(BaseModel):
    model_config = {"extra": "forbid"}
    project_id: int
    payable_total: Decimal = Field(ge=0, max_digits=18, decimal_places=4)
    receipt_date: date | None = None


class TextReceiptProjectInput(BaseModel):
    model_config = {"extra": "forbid"}
    project_id: int


class ClientPaymentInput(BaseModel):
    model_config = {"extra": "forbid"}
    project_id: int | None = None
    project_name: str | None = Field(default=None, min_length=1, max_length=120)
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    payment_kind: str = Field(default="client_payment", pattern="^(advance|client_payment)$")

@router.get("/projects")
async def projects() -> Any:
    return await _call(list_projects, "Could not load projects.", "projects")


@router.get("/projects/summaries")
async def project_summaries(
    date_from: date | None = None,
    date_to: date | None = None,
    status: str = "all",
    include_archived: bool = False,
) -> Any:
    return await _call(list_project_summaries, "Could not load project totals.", "projects", date_from, date_to, status, include_archived)


@router.get("/projects/{project_id}/summary")
async def project_summary(
    project_id: int,
    date_from: date | None = None,
    date_to: date | None = None,
) -> Any:
    return await _call(get_project_summary, "Could not load project totals.", "summary", project_id, date_from, date_to)


@router.get("/projects/{project_id}/receipts")
async def project_receipts(
    project_id: int,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    date_basis: str = Query(default="message"),
    label: str | None = Query(default=None, max_length=120),
) -> Any:
    if date_from and date_to and date_from > date_to:
        return JSONResponse(status_code=422, content={"code": "invalid_date_range", "message": "Start date must be on or before end date."})
    if date_basis not in {"message", "receipt"}:
        return JSONResponse(status_code=422, content={"code": "invalid_date_basis", "message": "Choose message or receipt date."})
    try:
        receipts = await run_in_threadpool(
            list_project_receipts, project_id, limit + 1, offset, date_from, date_to, date_basis, label,
        )
        has_more = len(receipts) > limit
        return {"schema_version": "1", "receipts": receipts[:limit],
                "pagination": {"limit": limit, "offset": offset, "has_more": has_more,
                               "next_offset": offset + limit if has_more else None}}
    except ProjectStoreError as exc:
        return JSONResponse(status_code=exc.status_code, content={"code": exc.code, "message": "Project was not found."})
    except Exception:
        logger.exception("Could not load project receipts for project %s", project_id)
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Could not load project receipts."})


@router.post("/projects", status_code=201)
async def create_project_route(payload: ProjectInput) -> Any:
    return await _call(create_project, "Could not create project.", "project", payload.name)


@router.patch("/projects/{project_id}")
async def rename_project_route(project_id: int, payload: ProjectInput) -> Any:
    return await _call(rename_project, "Could not rename project.", "project", project_id, payload.name)


@router.post("/projects/{project_id}/archive")
async def archive_project_route(project_id: int) -> Any:
    return await _call(set_project_archived, "Could not archive project.", "project", project_id, True)


@router.post("/projects/{project_id}/restore")
async def restore_project_route(project_id: int) -> Any:
    return await _call(set_project_archived, "Could not restore project.", "project", project_id, False)


@router.delete("/projects/{project_id}")
async def delete_project_route(project_id: int) -> Any:
    return await _call(delete_project, "Could not delete project.", "project", project_id)


@router.get("/unassigned")
async def unassigned(limit: int = Query(default=100, ge=1, le=500), offset: int = Query(default=0, ge=0)) -> Any:
    try:
        receipts = await run_in_threadpool(list_unassigned_media, limit + 1, offset)
        has_more = len(receipts) > limit
        return {"schema_version": "1", "receipts": receipts[:limit],
                "pagination": {"limit": limit, "offset": offset, "has_more": has_more,
                               "next_offset": offset + limit if has_more else None}}
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Could not load unassigned receipts."})


@router.get("/unassigned/text-messages")
async def unassigned_text_messages(limit: int = Query(default=100, ge=1, le=500), offset: int = Query(default=0, ge=0)) -> Any:
    try:
        messages = await run_in_threadpool(list_unassigned_text_messages, limit + 1, offset)
        has_more = len(messages) > limit
        return {"schema_version": "1", "messages": messages[:limit],
                "pagination": {"limit": limit, "offset": offset, "has_more": has_more,
                               "next_offset": offset + limit if has_more else None}}
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Could not load unassigned text messages."})


@router.get("/text-messages/ignored")
async def ignored_text_messages(limit: int = Query(default=100, ge=1, le=500), offset: int = Query(default=0, ge=0)) -> Any:
    try:
        messages = await run_in_threadpool(list_ignored_text_messages, limit + 1, offset)
        has_more = len(messages) > limit
        return {"schema_version": "1", "messages": messages[:limit],
                "pagination": {"limit": limit, "offset": offset, "has_more": has_more,
                               "next_offset": offset + limit if has_more else None}}
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Could not load ignored messages."})


@router.post("/messages/{message_row_id}/restore")
async def restore_text_message_route(message_row_id: int) -> Any:
    try:
        await run_in_threadpool(restore_ignored_text_message, message_row_id)
        return {"schema_version": "1", "restored": True}
    except ValueError:
        return JSONResponse(status_code=404, content={"code": "text_message_not_found", "message": "Text message was not found."})
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Could not restore message."})


@router.post("/messages/{message_row_id}/text-analysis/retry")
async def retry_text_analysis_route(message_row_id: int) -> Any:
    try:
        await run_in_threadpool(retry_text_analysis, message_row_id)
        return {"schema_version": "1", "queued": True}
    except ValueError as exc:
        if str(exc) == "analysis_in_progress":
            return JSONResponse(status_code=409, content={"code": "analysis_in_progress", "message": "Message analysis is already running."})
        return JSONResponse(status_code=404, content={"code": "text_message_not_found", "message": "Text message was not found."})
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Could not queue message analysis."})


@router.post("/messages/{message_row_id}/text-receipt", status_code=201)
async def add_text_receipt_route(message_row_id: int, payload: TextReceiptInput) -> Any:
    return await _call(
        assign_text_message_to_project, "Could not add the Telegram message as a receipt.",
        "text_receipt", message_row_id, payload.project_id, payload.payable_total, payload.receipt_date,
    )


@router.post("/messages/{message_row_id}/client-payment", status_code=201)
async def add_client_payment_route(message_row_id: int, payload: ClientPaymentInput) -> Any:
    return await _call(
        assign_text_message_as_client_payment, "Could not add the Telegram message as client payment.",
        "client_payment", message_row_id, payload.project_id, payload.amount, payload.payment_kind, payload.project_name,
    )


@router.put("/client-payments/{payment_id}/project")
async def reassign_client_payment_route(payment_id: int, payload: TextReceiptProjectInput) -> Any:
    return await _call(
        reassign_client_payment_project, "Could not move client payment to another project.",
        "client_payment", payment_id, payload.project_id,
    )


@router.delete("/client-payments/{payment_id}")
async def delete_client_payment_route(payment_id: int) -> Any:
    result = await _call(delete_client_payment, "Could not delete client payment.", "result", payment_id)
    if isinstance(result, JSONResponse):
        return result
    return {"schema_version": "1", "deleted": True}


@router.put("/text-receipts/{text_receipt_id}/project")
async def reassign_text_receipt_project_route(text_receipt_id: int, payload: TextReceiptProjectInput) -> Any:
    return await _call(
        reassign_text_receipt_project, "Could not move text receipt to another project.",
        "text_receipt", text_receipt_id, payload.project_id,
    )


@router.delete("/text-receipts/{text_receipt_id}")
async def delete_text_receipt_route(text_receipt_id: int) -> Any:
    result = await _call(delete_text_receipt, "Could not delete text receipt.", "result", text_receipt_id)
    if isinstance(result, JSONResponse):
        return result
    return {"schema_version": "1", "deleted": True}


@router.post("/messages/{message_row_id}/ignore")
async def ignore_text_message_route(message_row_id: int) -> Any:
    result = await _call(ignore_text_message, "Could not ignore the Telegram message.", "result", message_row_id)
    if isinstance(result, JSONResponse):
        return result
    return {"schema_version": "1", "ignored": True}


@router.delete("/messages/{message_row_id}")
async def delete_text_message_route(message_row_id: int) -> Any:
    result = await _call(delete_unassigned_text_message, "Could not delete the Telegram message.", "result", message_row_id)
    if isinstance(result, JSONResponse):
        return result
    return {"schema_version": "1", "deleted": True}


@router.put("/media/{media_id}/project")
async def assign_project_route(media_id: int, payload: AssignmentInput) -> Any:
    result = await _call(assign_media_project, "Could not assign receipt.", "result", media_id, payload.project_id)
    if isinstance(result, JSONResponse):
        return result
    return {"schema_version": "1", "assigned": True}


@router.delete("/media/{media_id}")
async def delete_unassigned_media_route(media_id: int) -> Any:
    result = await _call(delete_unassigned_media, "Could not delete unassigned receipt.", "result", media_id)
    if isinstance(result, JSONResponse):
        return result
    return {"schema_version": "1", "deleted": True}


async def _call(function, failure_message: str, key: str, *args):
    try:
        value = await run_in_threadpool(function, *args)
        if key == "result":
            return {"schema_version": "1"}
        if isinstance(value, list):
            return {"schema_version": "1", key: value}
        return {"schema_version": "1", key: value}
    except ProjectStoreError as exc:
        messages = {
            "receipt_label_not_found": "This label has already been changed or removed.",
            "invalid_project_name": "Project names must contain 1 to 120 characters.",
            "project_name_collision": "That name already belongs to a project.",
            "project_not_found": "Project was not found.",
            "project_archived": "Archived projects cannot receive new receipts.",
            "text_message_not_found": "Text message was not found or has already been reviewed.",
            "text_receipt_not_found": "Text receipt was not found.",
            "invalid_receipt_amount": "Receipt amount must be a nonnegative decimal.",
            "receipt_not_found": "Receipt image was not found.",
            "media_not_found": "Receipt image was not found.",
            "media_already_assigned": "Receipt is already assigned to a project.",
            "invalid_date_range": "Start date must be on or before end date.",
            "invalid_summary_status": "Choose a supported project summary status.",
        }
        return JSONResponse(status_code=exc.status_code, content={"code": exc.code, "message": messages.get(exc.code, failure_message)})
    except Exception:
        logger.exception("Project operation failed: %s", failure_message)
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": failure_message})
