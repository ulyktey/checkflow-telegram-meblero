"""Authenticated Settings endpoints for Telegram user-account connection."""

from __future__ import annotations

from typing import Any
from uuid import UUID
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app import telegram_service

router = APIRouter(prefix="/api/v1/settings/telegram", tags=["Telegram settings"])


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StartLoginRequest(StrictModel):
    api_id: int = Field(gt=0, le=2_147_483_647)
    api_hash: SecretStr = Field(min_length=20, max_length=128)
    phone_number: str = Field(min_length=5, max_length=40)


class VerifyLoginRequest(StrictModel):
    challenge_id: UUID
    code: SecretStr | None = Field(default=None, max_length=32)
    two_factor_password: SecretStr | None = Field(default=None, max_length=128)


class ResendLoginCodeRequest(StrictModel):
    challenge_id: UUID


class SelectSourceRequest(StrictModel):
    chat_id: str = Field(min_length=1, max_length=80)


class PollingRequest(StrictModel):
    enabled: bool
    interval_minutes: int = Field(default=60, ge=5, le=1440)


@router.get("/status")
async def get_status() -> Any:
    try:
        return {"schema_version": "1", **await telegram_service.status()}
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"code": "storage_unavailable", "message": "Settings are unavailable."},
        )


@router.post("/start")
async def start_login(body: StartLoginRequest, request: Request) -> dict[str, object]:
    identity = request.state.access_identity
    try:
        challenge_id, phone_hint, delivery_method, next_delivery_method, resend_after_seconds = await telegram_service.start_login(
            body.api_id,
            body.api_hash.get_secret_value(),
            body.phone_number,
            identity.subject,
            identity.email,
        )
        return {
            "schema_version": "1",
            "challenge_id": str(challenge_id),
            "phone_hint": phone_hint,
            "delivery_method": delivery_method,
            "next_delivery_method": next_delivery_method,
            "resend_after_seconds": resend_after_seconds,
            "status": "code_required",
        }
    except telegram_service.TelegramFlowError as exc:
        _raise_flow_error(exc)


@router.post("/resend")
async def resend_login_code(body: ResendLoginCodeRequest, request: Request) -> dict[str, object]:
    identity = request.state.access_identity
    try:
        delivery_method, next_delivery_method, resend_after_seconds = await telegram_service.resend_login_code(
            body.challenge_id,
            identity.subject,
        )
        return {
            "schema_version": "1",
            "delivery_method": delivery_method,
            "next_delivery_method": next_delivery_method,
            "resend_after_seconds": resend_after_seconds,
            "status": "code_required",
        }
    except telegram_service.TelegramFlowError as exc:
        _raise_flow_error(exc)


@router.post("/verify")
async def verify_login(body: VerifyLoginRequest, request: Request) -> dict[str, object]:
    identity = request.state.access_identity
    try:
        result = await telegram_service.verify_login(
            body.challenge_id,
            identity.subject,
            body.code.get_secret_value() if body.code else None,
            body.two_factor_password.get_secret_value() if body.two_factor_password else None,
        )
        return {"schema_version": "1", **result}
    except telegram_service.TelegramFlowError as exc:
        _raise_flow_error(exc)


@router.get("/dialogs")
async def list_dialogs() -> dict[str, object]:
    try:
        return {"schema_version": "1", "dialogs": await telegram_service.list_dialogs()}
    except telegram_service.TelegramFlowError as exc:
        _raise_flow_error(exc)


@router.post("/sources")
async def add_source(body: SelectSourceRequest) -> dict[str, object]:
    try:
        source = await telegram_service.add_telegram_source(body.chat_id)
        return {"schema_version": "1", "source": source}
    except telegram_service.TelegramFlowError as exc:
        _raise_flow_error(exc)


@router.delete("/sources/{source_id}")
async def delete_source(source_id: int) -> dict[str, object]:
    try:
        await telegram_service.delete_source(source_id)
        return {"schema_version": "1", "status": "removed"}
    except telegram_service.TelegramFlowError as exc:
        _raise_flow_error(exc)


@router.post("/sources/{source_id}/test")
async def test_source(source_id: int) -> dict[str, object]:
    try:
        return {"schema_version": "1", **await telegram_service.test_source(source_id)}
    except telegram_service.TelegramFlowError as exc:
        _raise_flow_error(exc)


@router.put("/sources/{source_id}/polling")
async def set_polling(source_id: int, body: PollingRequest) -> dict[str, object]:
    try:
        return {"schema_version": "1", **await telegram_service.set_polling(source_id, body.enabled, body.interval_minutes)}
    except telegram_service.TelegramFlowError as exc:
        _raise_flow_error(exc)


@router.delete("/connection")
async def disconnect() -> dict[str, str]:
    await telegram_service.disconnect()
    return {"schema_version": "1", "status": "disconnected"}


def _raise_flow_error(error: telegram_service.TelegramFlowError) -> None:
    raise error
