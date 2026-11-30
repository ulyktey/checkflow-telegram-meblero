"""Authenticated encryption for persisted Telegram credentials and sessions."""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet

from shared.config import settings


def _fernet() -> Fernet:
    secret = settings.app_encryption_key.get_secret_value().encode("utf-8")
    key = base64.urlsafe_b64encode(hashlib.sha256(secret).digest())
    return Fernet(key)


def encrypt_secret(value: str) -> bytes:
    return _fernet().encrypt(value.encode("utf-8"))


def decrypt_secret(value: bytes) -> str:
    return _fernet().decrypt(value).decode("utf-8")
