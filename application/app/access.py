"""Cloudflare Access JWT verification and CSRF validation."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Request
from jwt import PyJWKClient

from shared.config import settings


@dataclass(frozen=True)
class AccessIdentity:
    subject: str
    email: str
    issuer: str


class AccessDenied(Exception):
    """Request has no valid reviewer identity."""


class AccessForbidden(Exception):
    """The verified identity is not on the application reviewer allowlist."""


@lru_cache(maxsize=1)
def _jwks_client() -> PyJWKClient:
    return PyJWKClient(settings.access_jwks_url, cache_keys=True, lifespan=3600)


def verify_access_assertion(assertion: str) -> AccessIdentity:
    signing_key = _jwks_client().get_signing_key_from_jwt(assertion)
    claims = jwt.decode(
        assertion,
        signing_key.key,
        algorithms=["RS256"],
        audience=settings.cloudflare_access_aud,
        issuer=settings.access_issuer,
        options={"require": ["iss", "aud", "exp", "nbf", "sub", "email"]},
    )
    email = str(claims.get("email", "")).strip()
    subject = str(claims.get("sub", "")).strip()
    if not subject:
        raise AccessDenied
    if email.casefold() not in settings.reviewer_email_set:
        raise AccessForbidden
    return AccessIdentity(subject=subject, email=email, issuer=settings.access_issuer)


async def authenticate(request: Request) -> AccessIdentity:
    if settings.auth_mode == "local":
        return AccessIdentity(subject="local", email="local@localhost", issuer="local")
    assertion = request.headers.get("Cf-Access-Jwt-Assertion")
    if not assertion:
        raise AccessDenied
    try:
        return verify_access_assertion(assertion)
    except AccessDenied:
        raise
    except AccessForbidden:
        raise
    except Exception as exc:
        # Do not include JWT or remote JWKS details in client-visible errors.
        raise AccessDenied from exc


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def csrf_is_valid(request: Request) -> bool:
    cookie_token = request.cookies.get("csrf_token", "")
    header_token = request.headers.get("X-CSRF-Token", "")
    origin = request.headers.get("Origin", "").rstrip("/")
    return bool(
        cookie_token
        and header_token
        and secrets.compare_digest(cookie_token, header_token)
        and origin == settings.public_origin
    )
