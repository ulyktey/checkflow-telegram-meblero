"""Bounded background receipt extraction through the OpenAI Responses API."""

from __future__ import annotations

import base64
import json
import logging
from pathlib import Path
from typing import Any

from openai import APIConnectionError, APIStatusError, APITimeoutError, AuthenticationError, BadRequestError, OpenAI, RateLimitError
from starlette.concurrency import run_in_threadpool

from shared.config import settings
from shared.extraction_store import get_claimed_media, save_extraction
from shared.job_queue import JobLeaseLost, claim_due_jobs, retry_job
from shared.provider_store import resolve_provider_credentials
from shared.openai_usage import record_response_usage
from shared.receipt_extraction import (
    EXTRACTION_INSTRUCTIONS,
    OUTPUT_SCHEMA,
    PROMPT_VERSION,
    SCHEMA_VERSION,
    ExtractionError,
    validate_model_output,
)

logger = logging.getLogger("receipt_inbox.worker.extraction")
IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


async def process_due_jobs() -> int:
    jobs = await run_in_threadpool(claim_due_jobs, 3)
    for job in jobs:
        try:
            await run_in_threadpool(_process_job, job)
            logger.info("Receipt extraction completed media_id=%s", job["media_file_id"])
        except JobLeaseLost:
            logger.warning("Receipt extraction stopped after its job lease was lost")
        except Exception as exc:
            error_code = _error_code(exc)
            try:
                await run_in_threadpool(retry_job, job["id"], job["lease_token"], error_code)
            except JobLeaseLost:
                logger.warning("Receipt extraction retry skipped after its lease was lost")
            except Exception as persist_error:
                logger.error("Could not persist receipt extraction failure (%s)", type(persist_error).__name__)
            logger.warning("Receipt extraction failed media_id=%s code=%s", job["media_file_id"], error_code)
    return len(jobs)


def _process_job(job: dict[str, Any]) -> None:
    api_key, model = resolve_provider_credentials()
    if not api_key:
        raise ExtractionError("provider_not_configured")
    media = get_claimed_media(job["id"], job["lease_token"])
    path = _private_media_path(media["storage_key"])
    if not path.is_file():
        raise ExtractionError("source_media_missing")
    mime_type = (media["mime_type"] or "").split(";", 1)[0].strip().lower()
    if mime_type not in IMAGE_MIME_TYPES:
        raise ExtractionError("unsupported_image_type")
    image_data = base64.b64encode(path.read_bytes()).decode("ascii")
    client = OpenAI(
        api_key=api_key,
        timeout=settings.openai_timeout_seconds,
        max_retries=0,
    )
    response = client.responses.create(
        model=model,
        instructions=EXTRACTION_INSTRUCTIONS,
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": "Extract the receipt fields from this image."},
                    {"type": "input_image", "detail": "high", "image_url": f"data:{mime_type};base64,{image_data}"},
                ],
            }
        ],
        text={"format": {"type": "json_schema", "name": "receipt_extraction_v1", "strict": True, "schema": OUTPUT_SCHEMA}},
        max_output_tokens=1200,
        store=False,
    )
    try:
        record_response_usage(getattr(response, "model", None) or model, "receipt_image", getattr(response, "usage", None))
    except Exception as usage_error:
        logger.warning("Could not record OpenAI usage (%s)", type(usage_error).__name__)
    if getattr(response, "status", None) == "incomplete":
        raise ExtractionError("incomplete_response")
    for output_item in getattr(response, "output", []) or []:
        for content in getattr(output_item, "content", []) or []:
            if getattr(content, "type", None) == "refusal":
                raise ExtractionError("provider_refusal")
    output_text = getattr(response, "output_text", None)
    if not output_text:
        raise ExtractionError("invalid_structured_output")
    try:
        raw = json.loads(output_text)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ExtractionError("invalid_structured_output") from exc
    validated = validate_model_output(raw)
    save_extraction(
        job["id"], job["lease_token"], SCHEMA_VERSION, media["sha256"],
        getattr(response, "model", None) or model,
        PROMPT_VERSION, getattr(response, "id", None), validated,
    )


def _private_media_path(storage_key: str) -> Path:
    root = Path(settings.media_root).resolve()
    target = (root / storage_key).resolve()
    if root not in target.parents:
        raise ExtractionError("storage_path_invalid")
    return target


def _error_code(exc: Exception) -> str:
    if isinstance(exc, ExtractionError):
        return exc.code
    if isinstance(exc, APITimeoutError):
        return "provider_timeout"
    if isinstance(exc, RateLimitError):
        return "provider_rate_limited"
    if isinstance(exc, AuthenticationError):
        return "provider_auth_failed"
    if isinstance(exc, BadRequestError):
        return "provider_bad_request"
    if isinstance(exc, APIConnectionError):
        return "provider_unavailable"
    if isinstance(exc, APIStatusError):
        return "provider_request_failed"
    return "extraction_unavailable"
