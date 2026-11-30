"""Reviewer endpoints for manual poll requests and poll status."""

from typing import Any

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from shared.ingestion_store import get_poll_status, list_recent_albums, request_manual_poll

router = APIRouter(prefix="/api/v1", tags=["Ingestion"])


@router.post("/poll/{source_id}", status_code=202)
async def manual_poll(source_id: int) -> Any:
    try:
        result = await run_in_threadpool(request_manual_poll, source_id)
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"code": "storage_unavailable", "message": "Could not queue a poll."},
        )
    if result == "queued":
        return {"schema_version": "1", "poll_status": "queued"}
    errors = {
        "telegram_disconnected": (409, "telegram_disconnected", "Connect Telegram before polling."),
        "source_not_found": (404, "source_not_found", "Telegram source was not found."),
        "poll_in_progress": (409, "poll_in_progress", "A poll is already queued or running."),
    }
    status_code, code, message = errors[result]
    return JSONResponse(status_code=status_code, content={"code": code, "message": message})


@router.get("/poll/status")
async def poll_status() -> Any:
    try:
        state = await run_in_threadpool(get_poll_status)
        return {"schema_version": "1", **state}
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"code": "storage_unavailable", "message": "Poll status is unavailable."},
        )


@router.get("/albums")
async def recent_albums(limit: int = Query(default=50, ge=1, le=500), offset: int = Query(default=0, ge=0)) -> Any:
    try:
        albums = await run_in_threadpool(list_recent_albums, limit + 1, offset)
        has_more = len(albums) > limit
        return {"schema_version": "1", "albums": albums[:limit],
                "pagination": {"limit": limit, "offset": offset, "has_more": has_more,
                               "next_offset": offset + limit if has_more else None}}
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"code": "storage_unavailable", "message": "Album context is unavailable."},
        )
