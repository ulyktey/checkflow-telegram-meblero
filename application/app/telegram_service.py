"""MTProto login and selected-dialog operations using the Telegram user account."""

from __future__ import annotations

import re
import logging
from uuid import UUID, uuid4

from telethon import TelegramClient, errors, types
from telethon.sessions import StringSession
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
    save_login_challenge,
    save_selected_source,
    set_polling_config,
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


async def start_login(api_id: int, api_hash: str, phone: str, subject: str, email: str) -> tuple[UUID, str]:
    if api_id <= 0 or len(api_hash.strip()) < 20 or not phone.strip():
        raise TelegramFlowError("validation_error", "Enter a valid Telegram API ID, API hash, and phone number.")
    client = TelegramClient(StringSession(), api_id, api_hash.strip())
    try:
        await client.connect()
        sent_code = await client.send_code_request(phone.strip())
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
        )
        return challenge_id, _mask_phone(phone)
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


async def select_source(chat_id: str, confirm_change: bool) -> dict[str, str]:
    current = await _store(get_connection)
    if not current or current["connection_state"] != "connected":
        raise TelegramFlowError("telegram_disconnected", "Connect Telegram before choosing a source.", 409)
    if current["selected_chat_id"] and current["selected_chat_id"] != chat_id and not confirm_change:
        raise TelegramFlowError("source_change_confirmation_required", "Confirm changing the monitored source.", 409)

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
        await _store(
            save_selected_source,
            str(selected.id),
            title,
            chat_type,
            peer_kind,
            int(selected.entity.id),
            getattr(selected.entity, "access_hash", None),
        )
        return {"chat_id": str(selected.id), "title": title, "type": chat_type}
    except TelegramFlowError:
        raise
    except Exception as exc:
        await _raise_client_error(exc, "Could not select this Telegram dialog.")
    finally:
        await _close_client(client)


async def test_source() -> dict[str, object]:
    current = await _store(get_connection)
    if not current or not current["selected_chat_id"]:
        raise TelegramFlowError("source_not_selected", "Select a Telegram source first.", 409)
    client = await _connected_client()
    try:
        dialogs = await client.get_dialogs(limit=None)
        selected = next((dialog for dialog in dialogs if str(dialog.id) == current["selected_chat_id"]), None)
        if selected is None:
            raise TelegramFlowError("dialog_not_accessible", "Saved source is no longer accessible.", 403)
        latest = await client.get_messages(selected.entity, limit=1)
        return {
            "source_title": current["selected_chat_title"],
            "recent_messages_found": len(latest),
            "latest_message_at": latest[0].date.isoformat() if latest else None,
        }
    except TelegramFlowError:
        raise
    except Exception as exc:
        await _raise_client_error(exc, "Could not read the selected Telegram source.")
    finally:
        await _close_client(client)


async def set_polling(enabled: bool, interval_minutes: int) -> dict[str, object]:
    current = await _store(get_connection)
    if not current or current["connection_state"] != "connected":
        raise TelegramFlowError("telegram_disconnected", "Connect Telegram before changing polling.", 409)
    if enabled and not current["selected_chat_id"]:
        raise TelegramFlowError("source_not_selected", "Select a Telegram source before enabling polling.", 409)
    if not 5 <= interval_minutes <= 1440:
        raise TelegramFlowError("validation_error", "Polling interval must be between 5 and 1440 minutes.")
    await _store(set_polling_config, enabled, interval_minutes)
    return {"polling_enabled": enabled, "poll_interval_minutes": interval_minutes}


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
    if not connection:
        return {
            "connection_state": "disconnected",
            "phone_hint": None,
            "selected_source": None,
            "polling_enabled": False,
            "poll_interval_minutes": 60,
            "last_successful_poll_at": None,
            "updated_at": None,
        }
    selected = None
    if connection["selected_chat_id"]:
        selected = {
            "id": connection["selected_chat_id"],
            "title": connection["selected_chat_title"],
            "type": connection["selected_chat_type"],
        }
    return {
        "connection_state": connection["connection_state"],
        "phone_hint": connection["phone_hint"],
        "selected_source": selected,
        "polling_enabled": connection["polling_enabled"],
        "poll_interval_minutes": connection["poll_interval_minutes"],
        "last_successful_poll_at": connection["last_successful_poll_at"].isoformat()
        if connection["last_successful_poll_at"] else None,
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


