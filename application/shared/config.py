"""Validated runtime configuration shared by API and worker."""

from __future__ import annotations

from functools import cached_property
from typing import Literal
from urllib.parse import urlparse

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    auth_mode: Literal["local", "cloudflare"] = "cloudflare"
    database_url: SecretStr
    cloudflare_access_team_domain: str | None = None
    cloudflare_access_aud: str | None = None
    public_origin: str = "http://127.0.0.1:8080"
    app_encryption_key: SecretStr
    media_root: str = "/var/lib/receipt-inbox/media"
    openai_api_key: SecretStr = SecretStr("")
    openai_model: str = "gpt-6-luna"
    openai_timeout_seconds: int = 60

    @model_validator(mode="after")
    def validate_auth_configuration(self) -> "Settings":
        parsed = urlparse(self.public_origin)
        if not parsed.netloc or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
            raise ValueError("PUBLIC_ORIGIN must be an origin without a path, query, or fragment")

        if self.auth_mode == "cloudflare":
            missing = [
                name for name, value in (
                    ("CLOUDFLARE_ACCESS_TEAM_DOMAIN", self.cloudflare_access_team_domain),
                    ("CLOUDFLARE_ACCESS_AUD", self.cloudflare_access_aud),
                ) if not value or not value.strip()
            ]
            if missing:
                raise ValueError(f"Cloudflare auth mode requires {', '.join(missing)}")
            if parsed.scheme != "https":
                raise ValueError("Cloudflare auth mode requires an HTTPS PUBLIC_ORIGIN")

            self.cloudflare_access_team_domain = (
                self.cloudflare_access_team_domain.removeprefix("https://")
                .removeprefix("http://").rstrip("/")
            )
        elif parsed.scheme not in ("http", "https") or parsed.hostname not in {
            "localhost", "127.0.0.1", "::1"
        }:
            raise ValueError("Local auth mode only allows a localhost PUBLIC_ORIGIN")
        self.public_origin = self.public_origin.rstrip("/")
        return self

    @cached_property
    def access_issuer(self) -> str:
        return f"https://{self.cloudflare_access_team_domain}"

    @cached_property
    def access_jwks_url(self) -> str:
        return f"{self.access_issuer}/cdn-cgi/access/certs"


settings = Settings()
