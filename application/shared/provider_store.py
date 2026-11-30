"""Encrypted workspace-level OpenAI configuration shared by API and worker."""

from __future__ import annotations

from sqlalchemy import text

from shared.audit import engine
from shared.config import settings
from shared.secret_box import decrypt_secret, encrypt_secret


def public_provider_settings() -> dict[str, str | bool]:
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT openai_api_key_encrypted, openai_model FROM provider_settings WHERE id = 1")
        ).mappings().first()
    saved_key = decrypt_secret(row["openai_api_key_encrypted"]) if row and row["openai_api_key_encrypted"] else ""
    environment_key = settings.openai_api_key.get_secret_value()
    return {
        "provider": "openai",
        "model": row["openai_model"] if row and row["openai_model"] else settings.openai_model,
        "configured": bool(saved_key or environment_key),
        "credential_source": "workspace" if saved_key else "environment" if environment_key else "missing",
    }


def resolve_provider_credentials() -> tuple[str, str]:
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT openai_api_key_encrypted, openai_model FROM provider_settings WHERE id = 1")
        ).mappings().first()
    api_key = decrypt_secret(row["openai_api_key_encrypted"]) if row and row["openai_api_key_encrypted"] else settings.openai_api_key.get_secret_value()
    model = row["openai_model"] if row and row["openai_model"] else settings.openai_model
    return api_key, model


def save_provider_settings(model: str, api_key: str | None, use_environment: bool) -> dict[str, str | bool]:
    with engine.begin() as connection:
        if use_environment:
            connection.execute(text("DELETE FROM provider_settings WHERE id = 1"))
        else:
            existing = connection.execute(
                text("SELECT openai_api_key_encrypted FROM provider_settings WHERE id = 1 FOR UPDATE")
            ).mappings().first()
            encrypted_key = encrypt_secret(api_key) if api_key else (existing["openai_api_key_encrypted"] if existing else None)
            connection.execute(
                text("""INSERT INTO provider_settings (id, openai_api_key_encrypted, openai_model)
                       VALUES (1, :api_key, :model)
                       ON CONFLICT (id) DO UPDATE SET openai_api_key_encrypted = EXCLUDED.openai_api_key_encrypted,
                         openai_model = EXCLUDED.openai_model, updated_at = now()"""),
                {"api_key": encrypted_key, "model": model},
            )
    return public_provider_settings()
