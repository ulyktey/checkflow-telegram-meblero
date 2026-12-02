"""Server-only OpenAI credentials and model configuration."""

from __future__ import annotations

from shared.config import settings


def public_provider_status() -> dict[str, str | bool]:
    configured = bool(settings.openai_api_key.get_secret_value())
    return {
        "provider": "openai",
        "configured": configured,
        "credential_source": "environment" if configured else "missing",
    }


def resolve_provider_credentials() -> tuple[str, str]:
    return settings.openai_api_key.get_secret_value(), settings.openai_model
