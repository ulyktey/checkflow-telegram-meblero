"""FastAPI application security boundary."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.concurrency import run_in_threadpool

from app.access import (
    AccessDenied,
    AccessForbidden,
    AccessIdentity,
    authenticate,
    csrf_is_valid,
    new_csrf_token,
)
from app.telegram_routes import router as telegram_router
from app.ingestion_routes import router as ingestion_router
from app.project_routes import router as project_router
from app.extraction_routes import router as extraction_router
from app.review_routes import router as review_router
from app.provider_routes import router as provider_router
from app.export_routes import router as export_router
from app.telegram_service import TelegramFlowError
from shared.audit import AuditIdentity, check_database, record_access
from shared.config import settings

app = FastAPI(title="Telegram Receipt Inbox", version="0.1.0")
PUBLIC_PATHS = {"/health/live", "/health/ready"}
MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
logger = logging.getLogger("receipt_inbox.access")
app.include_router(telegram_router)
app.include_router(ingestion_router)
app.include_router(project_router)
app.include_router(extraction_router)
app.include_router(review_router)
app.include_router(provider_router)
app.include_router(export_router)


@app.exception_handler(TelegramFlowError)
async def telegram_flow_error_handler(_request: Request, exc: TelegramFlowError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "message": exc.message},
    )


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(_request: Request, _exc: RequestValidationError) -> JSONResponse:
    # Avoid echoing request values such as API hashes, login codes, and 2FA passwords.
    return JSONResponse(
        status_code=422,
        content={"code": "validation_error", "message": "Request data is invalid."},
    )


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code, message = {
        404: ("not_found", "The requested API resource was not found."),
        405: ("method_not_allowed", "This API method is not supported for the resource."),
    }.get(exc.status_code, ("request_failed", "The API request could not be completed."))
    return JSONResponse(status_code=exc.status_code, content={"code": code, "message": message})


@app.middleware("http")
async def reviewer_boundary(request: Request, call_next):
    if request.url.path in PUBLIC_PATHS:
        return await call_next(request)

    try:
        identity = await authenticate(request)
    except AccessDenied:
        return JSONResponse(
            status_code=401,
            content={"code": "unauthenticated", "message": "Valid reviewer access is required."},
        )
    except AccessForbidden:
        return JSONResponse(
            status_code=403,
            content={"code": "invalid_access_identity", "message": "Reviewer identity is not allowed."},
        )

    request.state.access_identity = identity
    if request.method in MUTATING_METHODS and not csrf_is_valid(request):
        try:
            await _audit(identity, "csrf_denied", request.method, request.url.path)
        except Exception:
            return _audit_unavailable()
        return JSONResponse(
            status_code=403,
            content={"code": "csrf_or_forbidden", "message": "Request origin or CSRF token is invalid."},
        )

    response = await call_next(request)
    try:
        await _audit(identity, "http_request", request.method, request.url.path)
    except Exception:
        return _audit_unavailable()
    return response


async def _audit(identity: AccessIdentity, action: str, method: str, path: str) -> None:
    try:
        await run_in_threadpool(
            record_access,
            AuditIdentity(issuer=identity.issuer, subject=identity.subject, email=identity.email),
            action,
            method,
            path,
        )
    except Exception as exc:
        logger.error("Access audit persistence failed (%s)", type(exc).__name__)
        raise


def _audit_unavailable() -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={"code": "audit_unavailable", "message": "Request audit storage is unavailable."},
    )


@app.get("/health/live", include_in_schema=False)
async def liveness() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", include_in_schema=False)
async def readiness() -> Any:
    try:
        await run_in_threadpool(check_database)
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "dependency": "database"},
        )
    return {"status": "ready"}


@app.get("/api/v1/csrf")
async def csrf_token(response: Response) -> dict[str, str]:
    token = new_csrf_token()
    response.set_cookie(
        "csrf_token",
        token,
        secure=settings.public_origin.startswith("https://"),
        httponly=False,
        samesite="strict",
        path="/",
    )
    return {"schema_version": "1", "csrf_token": token}


@app.get("/api/v1/me")
async def current_reviewer(request: Request) -> dict[str, str]:
    identity: AccessIdentity = request.state.access_identity
    return {
        "schema_version": "1",
        "subject": identity.subject,
        "email": identity.email,
    }
