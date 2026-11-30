"""Authenticated OpenAI provider configuration endpoints."""

from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from starlette.concurrency import run_in_threadpool

from shared.provider_store import public_provider_settings, save_provider_settings
from shared.openai_usage import get_usage_summary

router = APIRouter(prefix="/api/v1/settings/provider", tags=["Provider settings"])


@router.get("/usage")
async def provider_usage() -> Any:
    try:
        return {"schema_version": "1", **await run_in_threadpool(get_usage_summary)}
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "OpenAI usage history is unavailable."})


class ProviderSettingsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str = Field(min_length=1, max_length=120)
    api_key: SecretStr | None = Field(default=None, min_length=20, max_length=512)
    use_environment: bool = False


@router.get("")
async def get_provider_settings() -> Any:
    try:
        return {"schema_version": "1", **await run_in_threadpool(public_provider_settings)}
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Provider settings are unavailable."})


@router.put("")
async def update_provider_settings(payload: ProviderSettingsInput) -> Any:
    model = payload.model.strip()
    if not model:
        return JSONResponse(status_code=422, content={"code": "invalid_model", "message": "Enter an OpenAI model name."})
    try:
        result = await run_in_threadpool(
            save_provider_settings, model, payload.api_key.get_secret_value() if payload.api_key else None,
            payload.use_environment,
        )
        return {"schema_version": "1", **result}
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Provider settings could not be saved."})
