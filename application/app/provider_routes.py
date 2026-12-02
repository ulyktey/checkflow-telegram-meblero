"""Authenticated OpenAI provider status and usage endpoints."""

from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from shared.openai_usage import get_usage_summary
from shared.provider_store import public_provider_status

router = APIRouter(prefix="/api/v1/settings/provider", tags=["Provider settings"])


@router.get("")
async def get_provider_status() -> Any:
    return {"schema_version": "1", **public_provider_status()}


@router.get("/usage")
async def provider_usage() -> Any:
    try:
        return {"schema_version": "1", **await run_in_threadpool(get_usage_summary)}
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "OpenAI usage history is unavailable."})
