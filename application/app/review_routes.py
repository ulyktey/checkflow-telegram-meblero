"""Authenticated receipt review, correction, and decision endpoints."""

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.access import AccessIdentity
from shared.review_store import (
    ReviewError,
    confirm_receipt,
    get_private_image,
    get_receipt_detail,
    list_review_queue,
    mark_possible_duplicate,
    request_receipt_reprocessing,
    reject_receipt,
    resolve_duplicate,
    save_corrections,
)

router = APIRouter(prefix="/api/v1/receipts", tags=["Receipt review"])


class CorrectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    payable_total: Decimal | None = Field(default=None, max_digits=18, decimal_places=4)
    currency: str | None = Field(default=None, max_length=3)
    receipt_date: date | None = None
    document_type: str | None = Field(default=None, max_length=40)
    payment_mark: str | None = Field(default=None, max_length=20)
    project_id: int | None = None


class DuplicateResolutionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_duplicate: bool
    duplicate_of_media_id: int | None = None


@router.get("/review-queue")
async def review_queue(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    status: str = "all",
    q: str | None = Query(default=None, max_length=200),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    project_id: int | None = Query(default=None, ge=1),
):
    allowed_statuses = {"all", "pending", "processing", "extracted", "confirmed", "rejected", "possible_duplicate", "duplicate"}
    if status not in allowed_statuses:
        return JSONResponse(status_code=422, content={"code": "invalid_review_status", "message": "Choose a supported receipt status."})
    if date_from and date_to and date_from > date_to:
        return JSONResponse(status_code=422, content={"code": "invalid_date_range", "message": "Start date must be on or before end date."})
    try:
        items = await run_in_threadpool(
            list_review_queue, limit + 1, offset, None if status == "all" else status,
            q, date_from, date_to, project_id,
        )
        has_more = len(items) > limit
        return {"schema_version": "1", "receipts": items[:limit],
                "pagination": {"limit": limit, "offset": offset, "has_more": has_more,
                               "next_offset": offset + limit if has_more else None}}
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Review queue is unavailable."})


@router.get("/{media_id}")
async def receipt_detail(media_id: int):
    try:
        detail = await run_in_threadpool(get_receipt_detail, media_id)
        return {"schema_version": "1", **detail}
    except ReviewError as exc:
        return _review_error(exc)
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Receipt detail is unavailable."})


@router.get("/{media_id}/image")
async def receipt_image(media_id: int):
    try:
        path, mime_type = await run_in_threadpool(get_private_image, media_id)
        return FileResponse(path, media_type=mime_type, headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})
    except ReviewError as exc:
        return _review_error(exc)
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Receipt image is unavailable."})


@router.post("/{media_id}/reprocess")
async def reprocess_receipt(media_id: int, request: Request):
    identity: AccessIdentity = request.state.access_identity
    try:
        await run_in_threadpool(
            request_receipt_reprocessing, media_id, identity.subject, identity.email
        )
        detail = await run_in_threadpool(get_receipt_detail, media_id)
        return {"schema_version": "1", **detail}
    except ReviewError as exc:
        return _review_error(exc)
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Receipt could not be queued for reprocessing."})


@router.patch("/{media_id}")
async def save_receipt_corrections(media_id: int, payload: CorrectionInput, request: Request):
    identity: AccessIdentity = request.state.access_identity
    try:
        await run_in_threadpool(
            save_corrections, media_id, payload.model_dump(exclude_unset=True), identity.subject, identity.email
        )
        detail = await run_in_threadpool(get_receipt_detail, media_id)
        return {"schema_version": "1", **detail}
    except ReviewError as exc:
        return _review_error(exc)
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Receipt corrections could not be saved."})


@router.post("/{media_id}/confirm")
async def confirm_receipt_route(media_id: int, payload: CorrectionInput, request: Request):
    identity: AccessIdentity = request.state.access_identity
    try:
        await run_in_threadpool(
            confirm_receipt, media_id, payload.model_dump(exclude_unset=True), identity.subject, identity.email
        )
        detail = await run_in_threadpool(get_receipt_detail, media_id)
        return {"schema_version": "1", **detail}
    except ReviewError as exc:
        return _review_error(exc)
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Receipt could not be confirmed."})


@router.post("/{media_id}/reject")
async def reject_receipt_route(media_id: int, request: Request):
    identity: AccessIdentity = request.state.access_identity
    try:
        await run_in_threadpool(reject_receipt, media_id, identity.subject, identity.email)
        detail = await run_in_threadpool(get_receipt_detail, media_id)
        return {"schema_version": "1", **detail}
    except ReviewError as exc:
        return _review_error(exc)
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Receipt could not be rejected."})


@router.post("/{media_id}/possible-duplicate")
async def possible_duplicate_route(media_id: int, request: Request):
    identity: AccessIdentity = request.state.access_identity
    try:
        await run_in_threadpool(mark_possible_duplicate, media_id, identity.subject, identity.email)
        detail = await run_in_threadpool(get_receipt_detail, media_id)
        return {"schema_version": "1", **detail}
    except ReviewError as exc:
        return _review_error(exc)
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Duplicate status could not be saved."})


@router.post("/{media_id}/duplicate-resolution")
async def duplicate_resolution_route(media_id: int, payload: DuplicateResolutionInput, request: Request):
    identity: AccessIdentity = request.state.access_identity
    try:
        await run_in_threadpool(
            resolve_duplicate, media_id, payload.is_duplicate, payload.duplicate_of_media_id,
            identity.subject, identity.email,
        )
        detail = await run_in_threadpool(get_receipt_detail, media_id)
        return {"schema_version": "1", **detail}
    except ReviewError as exc:
        return _review_error(exc)
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Duplicate decision could not be saved."})


def _review_error(exc: ReviewError) -> JSONResponse:
    messages = {
        "receipt_not_found": "Receipt was not found.",
        "image_not_available": "Receipt image is not available yet.",
        "payable_total_required": "Enter a valid payable total before confirming.",
        "valid_currency_required": "Choose a valid currency before confirming.",
        "project_required": "Assign this receipt to a project before confirming.",
        "invalid_payable_total": "Payable total must be a nonnegative decimal amount.",
        "invalid_currency": "Currency must be a supported ISO 4217 code.",
        "invalid_document_type": "Choose a valid document type.",
        "invalid_payment_mark": "Choose a valid payment status.",
        "invalid_correction": "Receipt correction contains unsupported fields.",
        "project_not_found": "Project was not found.",
        "project_archived": "Archived projects cannot receive new receipts.",
        "duplicate_target_required": "Select the receipt this image duplicates.",
        "duplicate_target_not_found": "The selected duplicate receipt was not found.",
        "invalid_duplicate_target": "A receipt cannot be marked as its own duplicate.",
        "extraction_in_progress": "Receipt extraction is already queued or running.",
        "extraction_not_found": "There is no previous extraction to retry.",
        "duplicate_not_reprocessable": "An exact duplicate image cannot be reprocessed.",
    }
    return JSONResponse(status_code=exc.status_code, content={"code": exc.code, "message": messages.get(exc.code, "Receipt review action is invalid.")})
