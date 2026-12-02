"""PostgreSQL persistence for Telegram login and selected-source settings."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import text

from shared.audit import engine


def save_login_challenge(
    challenge_id: UUID,
    subject: str,
    email: str,
    api_id: bytes,
    api_hash: bytes,
    session: bytes,
    phone_code_hash: bytes,
    phone: bytes,
    phone_hint: str,
    next_delivery_method: str | None,
    resend_after_seconds: int | None,
) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """INSERT INTO telegram_login_challenges
                   (id, created_by_subject, created_by_email, api_id_encrypted,
                    api_hash_encrypted, session_encrypted, phone_code_hash_encrypted,
                    phone_encrypted, phone_hint, next_delivery_method, resend_at,
                    state, expires_at)
                   VALUES (:id, :subject, :email, :api_id, :api_hash, :session,
                           :phone_code_hash, :phone, :phone_hint, :next_delivery_method,
                           CASE WHEN :resend_after_seconds IS NULL THEN NULL
                                ELSE now() + (:resend_after_seconds * interval '1 second') END,
                           'code_required', :expires_at)"""
            ),
            {
                "id": str(challenge_id),
                "subject": subject,
                "email": email,
                "api_id": api_id,
                "api_hash": api_hash,
                "session": session,
                "phone_code_hash": phone_code_hash,
                "phone": phone,
                "phone_hint": phone_hint,
                "next_delivery_method": next_delivery_method,
                "resend_after_seconds": resend_after_seconds,
                "expires_at": datetime.now(timezone.utc) + timedelta(minutes=10),
            },
        )


def clear_reviewer_challenges(subject: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            text("DELETE FROM telegram_login_challenges WHERE created_by_subject = :subject OR expires_at <= now()"),
            {"subject": subject},
        )


def get_login_challenge(challenge_id: UUID, subject: str) -> dict | None:
    with engine.connect() as connection:
        row = connection.execute(
            text(
                """SELECT id, created_by_subject, created_by_email, api_id_encrypted,
                          api_hash_encrypted, session_encrypted, phone_code_hash_encrypted,
                          phone_encrypted, phone_hint, next_delivery_method, resend_at,
                          state, attempts, expires_at
                   FROM telegram_login_challenges
                   WHERE id = :id AND created_by_subject = :subject"""
            ),
            {"id": str(challenge_id), "subject": subject},
        ).mappings().first()
    return dict(row) if row else None


def update_challenge_code(
    challenge_id: UUID,
    phone_code_hash: bytes,
    next_delivery_method: str | None,
    resend_after_seconds: int | None,
    session: bytes,
) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """UPDATE telegram_login_challenges
                   SET phone_code_hash_encrypted = :phone_code_hash,
                       next_delivery_method = :next_delivery_method,
                       resend_at = CASE WHEN :resend_after_seconds IS NULL THEN NULL
                                        ELSE now() + (:resend_after_seconds * interval '1 second') END,
                       session_encrypted = :session
                   WHERE id = :id"""
            ),
            {
                "id": str(challenge_id),
                "phone_code_hash": phone_code_hash,
                "next_delivery_method": next_delivery_method,
                "resend_after_seconds": resend_after_seconds,
                "session": session,
            },
        )


def update_challenge_state(
    challenge_id: UUID,
    state: str,
    *,
    increment_attempt: bool = False,
    session: bytes | None = None,
) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """UPDATE telegram_login_challenges
                   SET state = :state, attempts = attempts + :increment,
                       session_encrypted = COALESCE(:session, session_encrypted)
                   WHERE id = :id"""
            ),
            {
                "id": str(challenge_id),
                "state": state,
                "increment": 1 if increment_attempt else 0,
                "session": session,
            },
        )


def delete_login_challenge(challenge_id: UUID) -> None:
    with engine.begin() as connection:
        connection.execute(
            text("DELETE FROM telegram_login_challenges WHERE id = :id"),
            {"id": str(challenge_id)},
        )


def save_connection(
    *, api_id: bytes, api_hash: bytes, session: bytes, phone_hint: str
) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """INSERT INTO telegram_connection
                   (id, api_id_encrypted, api_hash_encrypted, session_encrypted,
                    phone_hint, connection_state, polling_enabled, updated_at)
                   VALUES (1, :api_id, :api_hash, :session, :phone_hint, 'connected', FALSE, now())
                   ON CONFLICT (id) DO UPDATE SET
                     api_id_encrypted = EXCLUDED.api_id_encrypted,
                     api_hash_encrypted = EXCLUDED.api_hash_encrypted,
                     session_encrypted = EXCLUDED.session_encrypted,
                     phone_hint = EXCLUDED.phone_hint,
                     connection_state = 'connected',
                     polling_enabled = FALSE,
                     poll_status = 'idle',
                     poll_requested_at = NULL,
                     poll_lock_token = NULL,
                     poll_lock_expires_at = NULL,
                     next_poll_at = NULL,
                     updated_at = now()"""
            ),
            {"api_id": api_id, "api_hash": api_hash, "session": session, "phone_hint": phone_hint},
        )


def get_connection() -> dict | None:
    with engine.connect() as connection:
        row = connection.execute(
            text(
                """SELECT id, api_id_encrypted, api_hash_encrypted, session_encrypted,
                          phone_hint, connection_state, selected_chat_id,
                          selected_chat_title, selected_chat_type, selected_peer_kind,
                          selected_peer_id, selected_access_hash, polling_enabled,
                          poll_interval_minutes, last_message_id, poll_status,
                          poll_requested_at, poll_lock_token, poll_lock_expires_at,
                          last_poll_started_at, last_successful_poll_at, next_poll_at,
                          last_poll_error_code, updated_at
                   FROM telegram_connection WHERE id = 1"""
            )
        ).mappings().first()
    return dict(row) if row else None


def save_selected_source(
    chat_id: str,
    title: str,
    chat_type: str,
    peer_kind: str,
    peer_id: int,
    access_hash: int | None,
) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """UPDATE telegram_connection
                   SET selected_chat_id = :chat_id, selected_chat_title = :title,
                       selected_chat_type = :chat_type, selected_peer_kind = :peer_kind,
                       selected_peer_id = :peer_id, selected_access_hash = :access_hash,
                       last_message_id = CASE WHEN selected_chat_id IS DISTINCT FROM :chat_id
                                              THEN 0 ELSE last_message_id END,
                       last_successful_poll_at = CASE WHEN selected_chat_id IS DISTINCT FROM :chat_id
                                                      THEN NULL ELSE last_successful_poll_at END,
                       next_poll_at = CASE WHEN selected_chat_id IS DISTINCT FROM :chat_id
                                           THEN NULL ELSE next_poll_at END,
                       polling_enabled = FALSE, poll_status = 'idle', poll_requested_at = NULL,
                       poll_lock_token = NULL, poll_lock_expires_at = NULL,
                       updated_at = now()
                   WHERE id = 1 AND connection_state = 'connected'"""
            ),
            {
                "chat_id": chat_id,
                "title": title,
                "chat_type": chat_type,
                "peer_kind": peer_kind,
                "peer_id": peer_id,
                "access_hash": access_hash,
            },
        )


def add_source(
    chat_id: str, title: str, chat_type: str, peer_kind: str,
    peer_id: int, access_hash: int | None,
) -> dict | None:
    with engine.begin() as connection:
        row = connection.execute(
            text(
                """INSERT INTO telegram_sources
                   (connection_id, chat_id, title, chat_type, peer_kind, peer_id, access_hash,
                    next_poll_at)
                   SELECT 1, :chat_id, :title, :chat_type, :peer_kind, :peer_id, :access_hash, now()
                   WHERE EXISTS (SELECT 1 FROM telegram_connection
                                 WHERE id = 1 AND connection_state = 'connected')
                   ON CONFLICT (connection_id, chat_id) DO NOTHING
                   RETURNING id"""
            ),
            {"chat_id": chat_id, "title": title, "chat_type": chat_type,
             "peer_kind": peer_kind, "peer_id": peer_id, "access_hash": access_hash},
        ).mappings().first()
        if row:
            return dict(connection.execute(
                text("SELECT * FROM telegram_sources WHERE id = :id"), {"id": row["id"]}
            ).mappings().one())
        return None


def list_sources() -> list[dict]:
    with engine.connect() as connection:
        rows = connection.execute(
            text("""SELECT id, chat_id, title, chat_type, peer_kind, peer_id, access_hash,
                             polling_enabled, poll_interval_minutes, last_message_id, poll_status,
                             last_poll_started_at, last_successful_poll_at, next_poll_at,
                             last_poll_error_code, created_at
                      FROM telegram_sources WHERE connection_id = 1 ORDER BY created_at, id""")
        ).mappings().all()
    return [dict(row) for row in rows]


def update_source_polling(source_id: int, enabled: bool, interval_minutes: int) -> bool:
    with engine.begin() as connection:
        result = connection.execute(
            text("""UPDATE telegram_sources SET polling_enabled = :enabled,
                       poll_interval_minutes = :interval,
                       next_poll_at = CASE WHEN NOT :enabled THEN NULL
                         WHEN NOT polling_enabled THEN now()
                         ELSE now() + (:interval * interval '1 minute') END,
                       poll_status = CASE WHEN poll_status = 'error' THEN 'idle' ELSE poll_status END,
                       updated_at = now()
                   WHERE id = :id AND connection_id = 1
                     AND EXISTS (SELECT 1 FROM telegram_connection
                                 WHERE id = 1 AND connection_state = 'connected')"""),
            {"id": source_id, "enabled": enabled, "interval": interval_minutes},
        )
    return result.rowcount == 1


def remove_source(source_id: int) -> str:
    with engine.begin() as connection:
        row = connection.execute(
            text("SELECT poll_status FROM telegram_sources WHERE id = :id AND connection_id = 1 FOR UPDATE"),
            {"id": source_id},
        ).mappings().first()
        if not row:
            return "source_not_found"
        if row["poll_status"] in ("queued", "running"):
            return "poll_in_progress"
        connection.execute(text("DELETE FROM telegram_sources WHERE id = :id"), {"id": source_id})
        return "removed"


def set_polling_config(enabled: bool, interval_minutes: int) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """UPDATE telegram_connection
                   SET polling_enabled = :enabled,
                       poll_interval_minutes = :interval,
                       next_poll_at = CASE
                         WHEN NOT :enabled THEN NULL
                         WHEN NOT polling_enabled THEN now()
                         ELSE now() + (:interval * interval '1 minute')
                       END,
                       poll_status = CASE WHEN poll_status = 'error' THEN 'idle' ELSE poll_status END,
                       updated_at = now()
                   WHERE id = 1 AND connection_state = 'connected'
                     AND selected_chat_id IS NOT NULL"""
            ),
            {"enabled": enabled, "interval": interval_minutes},
        )


def mark_reauth_required() -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """UPDATE telegram_connection
                   SET connection_state = 'reauth_required', polling_enabled = FALSE,
                       poll_requested_at = NULL, poll_lock_token = NULL,
                       poll_lock_expires_at = NULL, poll_status = 'error',
                       last_poll_error_code = 'telegram_reauth_required',
                       updated_at = now()
                   WHERE id = 1"""
            )
        )


def disconnect() -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """UPDATE telegram_connection
                   SET api_id_encrypted = NULL, api_hash_encrypted = NULL,
                       session_encrypted = NULL, phone_hint = NULL,
                       connection_state = 'disconnected', polling_enabled = FALSE,
                       poll_requested_at = NULL, poll_lock_token = NULL,
                       poll_lock_expires_at = NULL, poll_status = 'idle',
                       updated_at = now()
                   WHERE id = 1"""
            )
        )
        connection.execute(text("DELETE FROM telegram_login_challenges"))


def challenge_is_expired(expires_at: datetime) -> bool:
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at <= datetime.now(timezone.utc)
