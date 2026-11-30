"""Restart-safe Telegram poller and private media downloader."""

from __future__ import annotations

import hashlib
import logging
import mimetypes
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from telethon import TelegramClient, errors, types
from telethon.sessions import StringSession
from sqlalchemy.exc import SQLAlchemyError

from shared.config import settings
from shared.ingestion_store import (
    PollLeaseLost,
    advance_poll_cursor,
    claim_due_poll,
    complete_poll,
    fail_poll,
    mark_media_downloaded,
    mark_media_failed,
    persist_source_page,
    renew_poll_lease,
    save_worker_session,
)
from shared.secret_box import decrypt_secret, encrypt_secret
from shared.telegram_store import mark_reauth_required
from starlette.concurrency import run_in_threadpool

logger = logging.getLogger("receipt_inbox.worker.ingestion")
PAGE_SIZE = 100
CURSOR_OVERLAP = 20


class IngestionError(RuntimeError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


async def poll_if_due() -> bool:
    token = uuid4()
    claim = await run_in_threadpool(claim_due_poll, token)
    if not claim:
        return False

    try:
        await _run_claimed_poll(claim, token)
        await run_in_threadpool(complete_poll, token)
        logger.info("Telegram poll completed")
    except PollLeaseLost:
        logger.warning("Telegram poll stopped after its lease was lost")
    except Exception as exc:
        code = _error_code(exc)
        try:
            await run_in_threadpool(fail_poll, token, code)
        except Exception:
            logger.error("Could not persist Telegram poll failure (%s)", type(exc).__name__)
        logger.warning("Telegram poll failed code=%s", code)
    return True


async def _run_claimed_poll(claim: dict[str, Any], token: UUID) -> None:
    api_id = int(decrypt_secret(claim["api_id_encrypted"]))
    api_hash = decrypt_secret(claim["api_hash_encrypted"])
    session_string = decrypt_secret(claim["session_encrypted"])
    chat_id = str(claim["selected_chat_id"])
    client = TelegramClient(StringSession(session_string), api_id, api_hash)
    try:
        await client.connect()
        if not await client.is_user_authorized():
            await run_in_threadpool(mark_reauth_required)
            raise IngestionError("telegram_reauth_required")
        entity = await _resolve_entity(client, claim)
        cursor = int(claim["last_message_id"] or 0)
        chat_folder = hashlib.sha256(chat_id.encode("utf-8")).hexdigest()[:20]

        while True:
            await run_in_threadpool(renew_poll_lease, token)
            messages = await client.get_messages(
                entity,
                limit=PAGE_SIZE,
                min_id=max(0, cursor - CURSOR_OVERLAP),
                reverse=True,
            )
            page = [message for message in messages if message is not None]
            if not page:
                break

            records = [_message_record(message, chat_folder) for message in page]
            media_items = await run_in_threadpool(
                persist_source_page,
                chat_id,
                records,
                token,
            )
            message_by_id = {int(message.id): message for message in page}
            for item in media_items:
                if item["download_state"] == "downloaded":
                    target = _private_path(item["storage_key"])
                    if target.is_file() and target.stat().st_size > 0:
                        continue
                message = message_by_id.get(int(item["message_id"]))
                if message is None:
                    raise IngestionError("source_message_missing")
                try:
                    path, digest, size = await _download_atomically(client, message, item)
                    await run_in_threadpool(
                        mark_media_downloaded,
                        item["media_file_id"],
                        digest,
                        size,
                        item["mime_type"],
                        token,
                    )
                    logger.debug("Stored Telegram media (%d bytes)", size)
                except PollLeaseLost:
                    raise
                except Exception as exc:
                    try:
                        await run_in_threadpool(
                            mark_media_failed,
                            item["media_file_id"],
                            _error_code(exc),
                            token,
                        )
                    except PollLeaseLost:
                        raise
                    raise IngestionError("media_download_failed") from exc

            page_max = max(int(message.id) for message in page)
            if page_max <= cursor:
                break
            await run_in_threadpool(advance_poll_cursor, token, page_max)
            cursor = page_max
            if len(page) < PAGE_SIZE:
                break

        refreshed = client.session.save()
        await run_in_threadpool(save_worker_session, token, encrypt_secret(refreshed))
    except PollLeaseLost:
        raise
    except errors.FloodWaitError as exc:
        raise IngestionError("telegram_rate_limited") from exc
    except errors.AuthKeyUnregisteredError as exc:
        await run_in_threadpool(mark_reauth_required)
        raise IngestionError("telegram_reauth_required") from exc
    except IngestionError:
        raise
    except Exception as exc:
        raise IngestionError("telegram_unavailable") from exc
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass


def _build_peer(claim: dict[str, Any]):
    kind = claim["selected_peer_kind"]
    peer_id = claim["selected_peer_id"]
    access_hash = claim["selected_access_hash"]
    if kind == "channel" and peer_id is not None and access_hash is not None:
        return types.InputPeerChannel(int(peer_id), int(access_hash))
    if kind == "chat" and peer_id is not None:
        return types.InputPeerChat(int(peer_id))
    if kind == "user" and peer_id is not None and access_hash is not None:
        return types.InputPeerUser(int(peer_id), int(access_hash))
    raise IngestionError("telegram_source_not_configured")


async def _resolve_entity(client: TelegramClient, claim: dict[str, Any]):
    if claim["selected_peer_kind"] and claim["selected_peer_id"] is not None:
        try:
            return _build_peer(claim)
        except IngestionError:
            pass
    # Compatibility for a source selected before peer metadata was migrated.
    dialogs = await client.get_dialogs(limit=None)
    selected = next((dialog for dialog in dialogs if str(dialog.id) == str(claim["selected_chat_id"])), None)
    if selected is None:
        raise IngestionError("telegram_source_unavailable")
    return selected.entity


def _message_record(message, chat_folder: str) -> dict[str, Any]:
    media: list[dict[str, Any]] = []
    document = message.document
    photo = message.photo
    file_info = message.file
    if photo is not None or (document is not None and file_info and (file_info.mime_type or "").startswith("image/")):
        media_object = photo if photo is not None else document
        media_id = str(media_object.id)
        extension = _safe_extension(getattr(file_info, "ext", None), file_info.mime_type if file_info else None)
        storage_key = f"telegram/{chat_folder}/{int(message.id)}/{media_id}{extension}"
        media.append(
            {
                "message_id": int(message.id),
                "telegram_media_id": media_id,
                "mime_type": file_info.mime_type if file_info else "image/jpeg",
                "storage_key": storage_key,
            }
        )

    forward = getattr(message, "fwd_from", None)
    forward_metadata = None
    if forward is not None:
        forward_date = getattr(forward, "date", None)
        forward_metadata = {
            "forwarded": True,
            "forwarded_at": forward_date.isoformat() if forward_date else None,
        }

    sent_at = message.date or datetime.now(timezone.utc)
    return {
        "message_id": int(message.id),
        "grouped_id": str(message.grouped_id) if message.grouped_id is not None else None,
        "sent_at": sent_at,
        "text": message.message or None,
        "sender_id": str(message.sender_id) if message.sender_id is not None else None,
        "forward_metadata": forward_metadata,
        "media": media,
    }


def _safe_extension(extension: str | None, mime_type: str | None) -> str:
    if extension and re.fullmatch(r"\.[A-Za-z0-9]{1,8}", extension):
        return extension.lower()
    guessed = mimetypes.guess_extension(mime_type or "")
    return guessed if guessed and re.fullmatch(r"\.[A-Za-z0-9]{1,8}", guessed) else ".bin"


def _private_path(storage_key: str) -> Path:
    root = Path(settings.media_root).resolve()
    target = (root / storage_key).resolve()
    if root not in target.parents:
        raise IngestionError("storage_path_invalid")
    return target


async def _download_atomically(client: TelegramClient, message, media: dict[str, Any]) -> tuple[Path, str, int]:
    target = _private_path(media["storage_key"])
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if target.is_file() and target.stat().st_size > 0:
        return target, _sha256(target), target.stat().st_size
    target.unlink(missing_ok=True)

    descriptor, temp_name = tempfile.mkstemp(
        prefix=f".{target.stem}.{uuid4().hex}.",
        suffix=f".part{target.suffix}",
        dir=target.parent,
    )
    os.close(descriptor)
    temp_path = Path(temp_name)
    try:
        result = await client.download_media(message, file=str(temp_path))
        downloaded = Path(result) if isinstance(result, str) else temp_path
        if not downloaded.is_file() or downloaded.stat().st_size == 0:
            raise IngestionError("media_download_failed")
        if downloaded != temp_path:
            os.replace(downloaded, temp_path)
        with temp_path.open("rb") as file_handle:
            os.fsync(file_handle.fileno())
        os.chmod(temp_path, 0o600)
        os.replace(temp_path, target)
        directory_fd = os.open(target.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        digest = _sha256(target)
        return target, digest, target.stat().st_size
    finally:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _error_code(exc: Exception) -> str:
    if isinstance(exc, IngestionError):
        return exc.code
    if isinstance(exc, PollLeaseLost):
        return "poll_lease_lost"
    if isinstance(exc, errors.FloodWaitError):
        return "telegram_rate_limited"
    if isinstance(exc, (OSError, PermissionError, SQLAlchemyError)):
        return "storage_unavailable"
    return "telegram_unavailable"
