"""MTProto login and selected-dialog operations using the Telegram user account."""

from __future__ import annotations

import re
import logging
from datetime import datetime, timezone
from uuid import UUID, uuid4

from telethon import TelegramClient, errors, types
from telethon.sessions import StringSession
from telethon.tl import functions
from shared.secret_box import decrypt_secret, encrypt_secret
from shared.telegram_store import (
    challenge_is_expired,
    clear_reviewer_challenges,
    disconnect as disconnect_connection,
    delete_login_challenge,
    get_connection,
    get_login_challenge,
    mark_reauth_required,
    save_connection,
    add_source,
    list_sources,
    update_source_polling,
    remove_source,
    save_login_challenge,
    update_challenge_code,
    update_challenge_state,
)

logger = logging.getLogger("receipt_inbox.telegram")


class TelegramFlowError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 422):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def _mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    return f"••••{digits[-2:]}" if len(digits) > 2 else "••••"


def _clean_title(title: str | None) -> str:
    return (title or "Telegram dialog").strip()[:300]


def _dialog_type(entity: object) -> str:
    if isinstance(entity, types.Channel):
        return "channel" if entity.broadcast else "group"
    if isinstance(entity, types.Chat):
        return "group"
    return "private"


async def start_login(api_id: int, api_hash: str, phone: str, subject: str, email: str) -> tuple[UUID, str, str, str | None, int | None]:
    if api_id <= 0 or len(api_hash.strip()) < 20 or not phone.strip():
        raise TelegramFlowError("validation_error", "Enter a valid Telegram API ID, API hash, and phone number.")
    client = TelegramClient(StringSession(), api_id, api_hash.strip())
    try:
        await client.connect()
        sent_code = await client.send_code_request(phone.strip())
        delivery_method = _code_delivery_method(sent_code)
        next_delivery_method = _code_delivery_method(getattr(sent_code, "next_type", None)) if getattr(sent_code, "next_type", None) else None
        resend_after_seconds = (getattr(sent_code, "timeout", None) or 0) if next_delivery_method else None
        # Uvicorn does not enable INFO for this application logger by default.
        # Keep this safe delivery hint visible in Docker logs without exposing secrets.
        logger.warning("Telegram login code requested (delivery_method=%s)", delivery_method)
        challenge_id = uuid4()
        await _store(clear_reviewer_challenges, subject)
        await _store(
            save_login_challenge,
            challenge_id,
            subject,
            email,
            encrypt_secret(str(api_id)),
            encrypt_secret(api_hash.strip()),
            encrypt_secret(client.session.save()),
            encrypt_secret(sent_code.phone_code_hash),
            encrypt_secret(phone.strip()),
            _mask_phone(phone),
            next_delivery_method,
            resend_after_seconds,
        )
        return challenge_id, _mask_phone(phone), delivery_method, next_delivery_method, resend_after_seconds
    except errors.PhoneNumberInvalidError as exc:
        raise TelegramFlowError("invalid_phone", "Telegram did not accept this phone number.") from exc
    except errors.FloodWaitError as exc:
        raise TelegramFlowError("telegram_rate_limited", "Telegram asked us to wait before trying again.", 429) from exc
    except TelegramFlowError:
        raise
    except Exception as exc:
        logger.warning("Telegram login start failed (exception_type=%s)", type(exc).__name__)
        raise TelegramFlowError("telegram_unavailable", "Could not start Telegram login.", 503) from exc
    finally:
        await _close_client(client)


def _code_delivery_method(sent_code: object) -> str:
    code_type = getattr(sent_code, "type", None)
    type_name = type(code_type).__name__
    return {
        "SentCodeTypeApp": "telegram_app",
        "SentCodeTypeSms": "sms",
        "SentCodeTypeCall": "call",
        "SentCodeTypeFlashCall": "flash_call",
        "SentCodeTypeMissedCall": "missed_call",
        "SentCodeTypeEmailCode": "email",
        "SentCodeTypeSetUpEmailRequired": "email_setup_required",
        "SentCodeTypeSetUpEmailSent": "email",
        "SentCodeTypeFragmentSms": "fragment_sms",
        "SentCodeTypeFirebaseSms": "sms",
        "SentCodeTypeSmsWord": "sms",
        "SentCodeTypeSmsPhrase": "sms",
        "CodeTypeSms": "sms",
        "CodeTypeCall": "call",
        "CodeTypeFlashCall": "flash_call",
        "CodeTypeMissedCall": "missed_call",
        "CodeTypeFragmentSms": "fragment_sms",
        "CodeTypeFirebaseSms": "sms",
        "CodeTypeSmsWord": "sms",
        "CodeTypeSmsPhrase": "sms",
    }.get(type_name, "other")


async def resend_login_code(challenge_id: UUID, subject: str) -> tuple[str, str | None, int | None]:
    challenge = await _store(get_login_challenge, challenge_id, subject)
    if not challenge:
        raise TelegramFlowError("challenge_not_found", "Login challenge was not found.", 404)
    if challenge_is_expired(challenge["expires_at"]):
        await _store(delete_login_challenge, challenge_id)
        raise TelegramFlowError("challenge_expired", "Login challenge expired. Start again.", 410)
    if challenge["state"] != "code_required":
        raise TelegramFlowError("resend_unavailable", "A login code cannot be resent at this step.", 409)
    if not challenge.get("next_delivery_method") or not challenge.get("resend_at"):
        raise TelegramFlowError("resend_unavailable", "Telegram has not provided another delivery method.", 409)
    resend_at = challenge["resend_at"]
    if resend_at.tzinfo is None:
        resend_at = resend_at.replace(tzinfo=timezone.utc)
    seconds_left = max(0, int((resend_at - datetime.now(timezone.utc)).total_seconds()))
    if seconds_left:
        raise TelegramFlowError("resend_too_early", f"Wait {seconds_left} seconds before requesting another code.", 429)

    api_id = int(decrypt_secret(challenge["api_id_encrypted"]))
    api_hash = decrypt_secret(challenge["api_hash_encrypted"])
    session = decrypt_secret(challenge["session_encrypted"])
    phone = decrypt_secret(challenge["phone_encrypted"])
    phone_code_hash = decrypt_secret(challenge["phone_code_hash_encrypted"])
    client = TelegramClient(StringSession(session), api_id, api_hash)
    try:
        await client.connect()
        sent_code = await client(functions.auth.ResendCodeRequest(phone, phone_code_hash))
        if not getattr(sent_code, "phone_code_hash", None):
            raise TelegramFlowError("resend_unavailable", "Telegram did not provide a new login code.", 409)
        delivery_method = _code_delivery_method(getattr(sent_code, "type", None))
        next_type = getattr(sent_code, "next_type", None)
        next_delivery_method = _code_delivery_method(next_type) if next_type else None
        resend_after_seconds = (getattr(sent_code, "timeout", None) or 0) if next_delivery_method else None
        await _store(
            update_challenge_code,
            challenge_id,
            encrypt_secret(sent_code.phone_code_hash),
            next_delivery_method,
            resend_after_seconds,
            encrypt_secret(client.session.save()),
        )
        logger.warning("Telegram login code resent (delivery_method=%s)", delivery_method)
        return delivery_method, next_delivery_method, resend_after_seconds
    except errors.PhoneCodeExpiredError as exc:
        await _store(delete_login_challenge, challenge_id)
        raise TelegramFlowError("challenge_expired", "Login challenge expired. Start again.", 410) from exc
    except errors.FloodWaitError as exc:
        raise TelegramFlowError("telegram_rate_limited", "Telegram asked us to wait before trying again.", 429) from exc
    except TelegramFlowError:
        raise
    except Exception as exc:
        logger.warning("Telegram login resend failed (exception_type=%s)", type(exc).__name__)
        raise TelegramFlowError("telegram_unavailable", "Could not resend Telegram login code.", 503) from exc
    finally:
        await _close_client(client)


async def verify_login(
    challenge_id: UUID,
    subject: str,
    code: str | None,
    two_factor_password: str | None,
) -> dict[str, str]:
    challenge = await _store(get_login_challenge, challenge_id, subject)
    if not challenge:
        raise TelegramFlowError("challenge_not_found", "Login challenge was not found.", 404)
    if challenge_is_expired(challenge["expires_at"]):
        await _store(delete_login_challenge, challenge_id)
        raise TelegramFlowError("challenge_expired", "Login challenge expired. Start again.", 410)
    if challenge["attempts"] >= 5:
        await _store(delete_login_challenge, challenge_id)
        raise TelegramFlowError("too_many_attempts", "Too many attempts. Start Telegram login again.", 429)

    api_id = int(decrypt_secret(challenge["api_id_encrypted"]))
    api_hash = decrypt_secret(challenge["api_hash_encrypted"])
    session = decrypt_secret(challenge["session_encrypted"])
    phone_code_hash = decrypt_secret(challenge["phone_code_hash_encrypted"])
    phone = decrypt_secret(challenge["phone_encrypted"]) if challenge.get("phone_encrypted") else ""
    if not phone:
        await _store(delete_login_challenge, challenge_id)
        raise TelegramFlowError("challenge_expired", "Login challenge expired. Start again.", 410)
    client = TelegramClient(StringSession(session), api_id, api_hash)
    needs_2fa = False
    authorized = False
    session_after = session
    try:
        await client.connect()
        if challenge["state"] == "password_required":
            if not two_factor_password:
                needs_2fa = True
            else:
                await client.sign_in(password=two_factor_password)
        else:
            if not code:
                raise TelegramFlowError("code_required", "Enter the Telegram login code.")
            await client.sign_in(
                phone=phone,
                phone_code_hash=phone_code_hash,
                code=code.strip(),
            )
    except errors.SessionPasswordNeededError:
        needs_2fa = True
    except errors.PhoneCodeInvalidError as exc:
        await _store(update_challenge_state, challenge_id, challenge["state"], increment_attempt=True)
        raise TelegramFlowError("invalid_code", "Telegram login code is invalid.") from exc
    except errors.PhoneCodeExpiredError as exc:
        await _store(delete_login_challenge, challenge_id)
        raise TelegramFlowError("code_expired", "Telegram login code expired. Start again.", 410) from exc
    except errors.PasswordHashInvalidError as exc:
        await _store(update_challenge_state, challenge_id, "password_required", increment_attempt=True)
        raise TelegramFlowError("invalid_2fa_password", "Telegram 2FA password is incorrect.") from exc
    except errors.FloodWaitError as exc:
        raise TelegramFlowError("telegram_rate_limited", "Telegram asked us to wait before trying again.", 429) from exc
    except TelegramFlowError:
        raise
    except Exception as exc:
        logger.warning("Telegram login verification failed (exception_type=%s)", type(exc).__name__)
        raise TelegramFlowError("telegram_unavailable", "Could not verify Telegram login.", 503) from exc
    finally:
        try:
            authorized = await client.is_user_authorized()
        except Exception:
            authorized = False
        try:
            session_after = client.session.save()
        except Exception:
            pass
        await _close_client(client)

    if needs_2fa:
        await _store(
            update_challenge_state,
            challenge_id,
            "password_required",
            session=encrypt_secret(session_after),
        )
        return {"status": "needs_2fa", "phone_hint": challenge["phone_hint"]}

    if not authorized:
        raise TelegramFlowError("login_incomplete", "Telegram login did not complete.", 409)
    await _store(
        save_connection,
        api_id=encrypt_secret(str(api_id)),
        api_hash=encrypt_secret(api_hash),
        session=encrypt_secret(session_after),
        phone_hint=challenge["phone_hint"],
    )
    await _store(delete_login_challenge, challenge_id)
    return {"status": "connected", "phone_hint": challenge["phone_hint"]}


async def list_dialogs() -> list[dict[str, str]]:
    client = await _connected_client()
    try:
        dialogs = await client.get_dialogs(limit=None)
        return [
            {
                "id": str(dialog.id),
                "title": _clean_title(dialog.title),
                "type": _dialog_type(dialog.entity),
            }
            for dialog in dialogs
            if isinstance(dialog.entity, (types.Channel, types.Chat, types.User))
        ]
    except Exception as exc:
        await _raise_client_error(exc, "Could not list Telegram dialogs.")
    finally:
        await _close_client(client)


async def add_telegram_source(chat_id: str) -> dict[str, object]:
    current = await _store(get_connection)
    if not current or current["connection_state"] != "connected":
        raise TelegramFlowError("telegram_disconnected", "Connect Telegram before adding a source.", 409)
    existing = await _store(list_sources)
    if any(source["chat_id"] == chat_id for source in existing):
        raise TelegramFlowError("source_already_added", "This Telegram source is already monitored.", 409)

    client = await _connected_client()
    try:
        dialogs = await client.get_dialogs(limit=None)
        selected = next((dialog for dialog in dialogs if str(dialog.id) == chat_id), None)
        if selected is None:
            raise TelegramFlowError("dialog_not_accessible", "This dialog is not accessible to the connected account.", 404)
        chat_type = _dialog_type(selected.entity)
        title = _clean_title(selected.title)
        if isinstance(selected.entity, types.Channel):
            peer_kind = "channel"
        elif isinstance(selected.entity, types.Chat):
            peer_kind = "chat"
        else:
            peer_kind = "user"
        source = await _store(
            add_source,
            str(selected.id),
            title,
            chat_type,
            peer_kind,
            int(selected.entity.id),
            getattr(selected.entity, "access_hash", None),
        )
        if not source:
            raise TelegramFlowError("source_already_added", "This Telegram source is already monitored.", 409)
        return {"id": int(source["id"]), "chat_id": str(selected.id), "title": title, "type": chat_type}
    except TelegramFlowError:
        raise
    except Exception as exc:
        await _raise_client_error(exc, "Could not select this Telegram dialog.")
    finally:
        await _close_client(client)


async def test_source(source_id: int) -> dict[str, object]:
    sources = await _store(list_sources)
    current = next((source for source in sources if int(source["id"]) == source_id), None)
    if not current:
        raise TelegramFlowError("source_not_found", "Telegram source was not found.", 404)
    client = await _connected_client()
    try:
        dialogs = await client.get_dialogs(limit=None)
        selected = next((dialog for dialog in dialogs if str(dialog.id) == current["chat_id"]), None)
        if selected is None:
            raise TelegramFlowError("dialog_not_accessible", "Saved source is no longer accessible.", 403)
        latest = await client.get_messages(selected.entity, limit=1)
        return {
            "source_title": current["title"],
            "recent_messages_found": len(latest),
            "latest_message_at": latest[0].date.isoformat() if latest else None,
        }
    except TelegramFlowError:
        raise
    except Exception as exc:
        await _raise_client_error(exc, "Could not read the selected Telegram source.")
    finally:
        await _close_client(client)


async def set_polling(source_id: int, enabled: bool, interval_minutes: int) -> dict[str, object]:
    current = await _store(get_connection)
    if not current or current["connection_state"] != "connected":
        raise TelegramFlowError("telegram_disconnected", "Connect Telegram before changing polling.", 409)
    if not 5 <= interval_minutes <= 1440:
        raise TelegramFlowError("validation_error", "Polling interval must be between 5 and 1440 minutes.")
    if not await _store(update_source_polling, source_id, enabled, interval_minutes):
        raise TelegramFlowError("source_not_found", "Telegram source was not found.", 404)
    return {"source_id": source_id, "polling_enabled": enabled, "poll_interval_minutes": interval_minutes}


async def delete_source(source_id: int) -> None:
    result = await _store(remove_source, source_id)
    if result == "source_not_found":
        raise TelegramFlowError("source_not_found", "Telegram source was not found.", 404)
    if result == "poll_in_progress":
        raise TelegramFlowError("poll_in_progress", "Wait for the current import to finish before removing this source.", 409)


async def disconnect() -> None:
    current = await _store(get_connection)
    if current and current["connection_state"] == "connected":
        try:
            client = await _connected_client()
            await client.log_out()
            await _close_client(client)
        except TelegramFlowError:
            pass
        except Exception:
            # The local encrypted session is still cleared below. A failed
            # remote logout must not leave the application polling.
            pass
    await _store(disconnect_connection)


async def status() -> dict[str, object]:
    connection = await _store(get_connection)
    sources = await _store(list_sources)
    if not connection:
        return {
            "connection_state": "disconnected",
            "phone_hint": None,
            "sources": [],
            "last_successful_poll_at": None,
            "updated_at": None,
        }
    return {
        "connection_state": connection["connection_state"],
        "phone_hint": connection["phone_hint"],
        "sources": [{**source,
                     "last_successful_poll_at": source["last_successful_poll_at"].isoformat() if source["last_successful_poll_at"] else None,
                     "next_poll_at": source["next_poll_at"].isoformat() if source["next_poll_at"] else None,
                     "created_at": source["created_at"].isoformat() if source["created_at"] else None}
                    for source in sources],
        "updated_at": connection["updated_at"].isoformat() if connection["updated_at"] else None,
    }


async def _connected_client() -> TelegramClient:
    connection = await _store(get_connection)
    if not connection or connection["connection_state"] != "connected":
        raise TelegramFlowError("telegram_disconnected", "Connect Telegram first.", 409)
    try:
        client = TelegramClient(
            StringSession(decrypt_secret(connection["session_encrypted"])),
            int(decrypt_secret(connection["api_id_encrypted"])),
            decrypt_secret(connection["api_hash_encrypted"]),
        )
        await client.connect()
        if not await client.is_user_authorized():
            await _close_client(client)
            await _store(mark_reauth_required)
            raise TelegramFlowError("telegram_reauth_required", "Reconnect the Telegram account.", 409)
        return client
    except TelegramFlowError:
        raise
    except Exception as exc:
        await _close_client(client)
        await _raise_client_error(exc, "Could not connect to Telegram.")


def _map_client_error(exc: Exception, fallback: str) -> TelegramFlowError:
    if isinstance(exc, errors.FloodWaitError):
        return TelegramFlowError("telegram_rate_limited", "Telegram asked us to wait before trying again.", 429)
    if isinstance(exc, errors.AuthKeyUnregisteredError):
        return TelegramFlowError("telegram_reauth_required", "Reconnect the Telegram account.", 409)
    if isinstance(exc, errors.ChatAdminRequiredError):
        return TelegramFlowError("dialog_permission_denied", "The connected account cannot access this dialog.", 403)
    return TelegramFlowError("telegram_unavailable", fallback, 503)


async def _raise_client_error(exc: Exception, fallback: str) -> None:
    flow_error = _map_client_error(exc, fallback)
    if flow_error.code == "telegram_reauth_required":
        await _store(mark_reauth_required)
    raise flow_error from exc


async def _store(function, *args, **kwargs):
    from starlette.concurrency import run_in_threadpool

    return await run_in_threadpool(function, *args, **kwargs)


async def _close_client(client: TelegramClient) -> None:
    try:
        await client.disconnect()
    except Exception:
        pass


