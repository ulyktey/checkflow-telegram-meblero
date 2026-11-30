"""Authenticated extraction progress and candidate data for the reviewer UI."""

from typing import Any

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from shared.extraction_store import list_extractions

router = APIRouter(prefix="/api/v1", tags=["Receipt extraction"])


@router.get("/extractions")
async def extractions(limit: int = Query(default=100, ge=1, le=500), offset: int = Query(default=0, ge=0)) -> Any:
    try:
        records = await run_in_threadpool(list_extractions, limit + 1, offset)
        has_more = len(records) > limit
        return {"schema_version": "1", "extractions": records[:limit],
                "pagination": {"limit": limit, "offset": offset, "has_more": has_more,
                               "next_offset": offset + limit if has_more else None}}
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"code": "storage_unavailable", "message": "Extraction status is unavailable."},
        )
