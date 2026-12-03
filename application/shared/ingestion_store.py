"""Durable polling, message, media, and extraction-job persistence."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text

from shared.audit import engine
from shared.project_store import resolve_album_project

POLL_LEASE_MINUTES = 10


class PollLeaseLost(RuntimeError):
    """The caller no longer owns the source polling lease."""


def request_manual_poll(source_id: int) -> str:
    with engine.begin() as connection:
        account = connection.execute(text("SELECT connection_state FROM telegram_connection WHERE id = 1")).mappings().first()
        if not account or account["connection_state"] != "connected":
            return "telegram_disconnected"
        row = connection.execute(text("""SELECT poll_status, poll_requested_at, poll_lock_expires_at
            FROM telegram_sources WHERE id = :id AND connection_id = 1 FOR UPDATE"""), {"id": source_id}).mappings().first()
        if not row:
            return "source_not_found"
        if row["poll_status"] == "running" and row["poll_lock_expires_at"] and row["poll_lock_expires_at"] > datetime.now(row["poll_lock_expires_at"].tzinfo):
            return "poll_in_progress"
        if row["poll_requested_at"]:
            return "poll_in_progress"
        connection.execute(text("""UPDATE telegram_sources SET poll_requested_at = now(),
            poll_status = 'queued', last_poll_error_code = NULL, updated_at = now() WHERE id = :id"""), {"id": source_id})
        return "queued"


def get_poll_status() -> dict[str, Any]:
    with engine.connect() as connection:
        account = connection.execute(text("SELECT connection_state FROM telegram_connection WHERE id = 1")).mappings().first()
        rows = connection.execute(text("""SELECT id, chat_id, title, chat_type, polling_enabled,
            poll_interval_minutes, last_message_id, poll_status, last_poll_started_at,
            last_successful_poll_at, next_poll_at, last_poll_error_code
            FROM telegram_sources WHERE connection_id = 1 ORDER BY created_at, id""")).mappings().all()
    return {"connection_state": account["connection_state"] if account else "disconnected",
            "sources": [{**dict(row), "id": int(row["id"]),
                         "last_poll_started_at": _iso(row["last_poll_started_at"]),
                         "last_successful_poll_at": _iso(row["last_successful_poll_at"]),
                         "next_poll_at": _iso(row["next_poll_at"])} for row in rows]}

def list_recent_albums(limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """WITH album_page AS (
                       SELECT id FROM telegram_albums WHERE connection_id = 1
                       ORDER BY updated_at DESC, id DESC LIMIT :limit OFFSET :offset
                   )
                   SELECT a.id AS album_id, a.chat_id, a.telegram_grouped_id,
                          a.label_candidate, a.label_source, a.association_status, a.label_evidence,
                          m.id AS message_row_id, m.message_id, m.sent_at, m.sender_id, m.text,
                          f.id AS media_file_id, f.telegram_media_id, f.mime_type,
                          f.size_bytes, f.sha256, f.download_state AS media_state
                   FROM album_page page JOIN telegram_albums a ON a.id = page.id
                   LEFT JOIN telegram_messages m ON m.album_id = a.id
                   LEFT JOIN media_files f ON f.telegram_message_id = m.id
                   ORDER BY a.updated_at DESC, m.message_id, f.id
                   LIMIT :row_limit"""
            ),
            {"limit": max(1, min(limit, 501)), "offset": max(0, offset),
             "row_limit": max(1, min(limit, 501)) * 20},
        ).mappings().all()
    albums: dict[int, dict[str, Any]] = {}
    for row in rows:
        album_id = int(row["album_id"])
        if album_id not in albums:
            albums[album_id] = {
                "id": album_id,
                "chat_id": row["chat_id"],
                "grouped_id": row["telegram_grouped_id"],
                "label_candidate": row["label_candidate"],
                "label_source": row["label_source"],
                "association_status": row["association_status"],
                "label_evidence": row["label_evidence"] or [],
                "messages": [],
            }
        if row["message_row_id"] is None:
            continue
        album = albums[album_id]
        message_row_id = int(row["message_row_id"])
        message = next((item for item in album["messages"] if item["row_id"] == message_row_id), None)
        if message is None:
            message = {
                "row_id": message_row_id,
                "message_id": int(row["message_id"]),
                "sent_at": _iso(row["sent_at"]),
                "sender_id": row["sender_id"],
                "text": row["text"],
                "media": [],
            }
            album["messages"].append(message)
        if row["media_file_id"] is not None:
            message["media"].append(
                {
                    "id": int(row["media_file_id"]),
                    "telegram_media_id": row["telegram_media_id"],
                    "mime_type": row["mime_type"],
                    "size_bytes": row["size_bytes"],
                    "sha256": row["sha256"],
                    "download_state": row["media_state"],
                }
            )
    return list(albums.values())[:limit]


def claim_due_poll(token: UUID) -> dict[str, Any] | None:
    with engine.begin() as connection:
        row = connection.execute(text("""WITH candidate AS (
              SELECT s.id FROM telegram_sources s JOIN telegram_connection c ON c.id = s.connection_id
              WHERE c.connection_state = 'connected'
                AND (s.poll_requested_at IS NOT NULL OR
                     (s.polling_enabled AND (s.next_poll_at IS NULL OR s.next_poll_at <= now())) OR
                     (s.poll_status = 'running' AND (s.poll_lock_expires_at IS NULL OR s.poll_lock_expires_at <= now())))
                AND (s.poll_status <> 'running' OR s.poll_lock_expires_at IS NULL OR s.poll_lock_expires_at <= now())
              ORDER BY (s.poll_requested_at IS NOT NULL) DESC, s.next_poll_at NULLS FIRST, s.id
              LIMIT 1 FOR UPDATE OF s SKIP LOCKED
            )
            UPDATE telegram_sources s SET poll_requested_at = NULL, poll_status = 'running',
              poll_lock_token = :token, poll_lock_expires_at = now() + (:lease_minutes * interval '1 minute'),
              last_poll_started_at = now(), last_poll_error_code = NULL, updated_at = now()
            FROM candidate, telegram_connection c WHERE s.id = candidate.id AND c.id = s.connection_id
            RETURNING s.id AS source_id, c.api_id_encrypted, c.api_hash_encrypted, c.session_encrypted,
              s.chat_id AS selected_chat_id, s.peer_kind AS selected_peer_kind,
              s.peer_id AS selected_peer_id, s.access_hash AS selected_access_hash,
              s.last_message_id, s.poll_interval_minutes, s.polling_enabled, s.poll_lock_token"""),
            {"token": str(token), "lease_minutes": POLL_LEASE_MINUTES}).mappings().first()
    return dict(row) if row else None

def renew_poll_lease(token: UUID) -> None:
    with engine.begin() as connection:
        result = connection.execute(
            text(
                """UPDATE telegram_sources
                   SET poll_lock_expires_at = now() + (:lease_minutes * interval '1 minute'),
                       updated_at = now()
                   WHERE poll_status = 'running' AND poll_lock_token = :token"""
            ),
            {"token": str(token), "lease_minutes": POLL_LEASE_MINUTES},
        )
        if result.rowcount != 1:
            raise PollLeaseLost("Telegram poll lease was lost")


def save_worker_session(token: UUID, encrypted_session: bytes) -> None:
    with engine.begin() as connection:
        _renew_in_transaction(connection, token)
        connection.execute(
            text("UPDATE telegram_connection SET session_encrypted = :session WHERE id = 1"),
            {"session": encrypted_session},
        )


def persist_source_page(chat_id: str, messages: list[dict[str, Any]], token: UUID) -> list[dict[str, Any]]:
    media_to_download: list[dict[str, Any]] = []
    album_rows: list[tuple[int, str | None, str]] = []
    standalone_text_ids: list[int] = []
    with engine.begin() as connection:
        _renew_in_transaction(connection, token)
        for message in messages:
            tombstoned = connection.execute(
                text("""SELECT 1 FROM deleted_telegram_messages
                       WHERE connection_id = 1 AND chat_id = :chat_id AND message_id = :message_id"""),
                {"chat_id": chat_id, "message_id": message["message_id"]},
            ).first()
            if tombstoned:
                continue
            has_media = bool(message["media"])
            result = connection.execute(
                text(
                    """INSERT INTO telegram_messages
                       (connection_id, chat_id, message_id, grouped_id, sent_at, text,
                        sender_id, forward_metadata, download_state)
                       VALUES (1, :chat_id, :message_id, :grouped_id, :sent_at, :text,
                               :sender_id, CAST(:forward_metadata AS JSONB), :download_state)
                       ON CONFLICT (connection_id, chat_id, message_id) DO UPDATE SET
                         grouped_id = EXCLUDED.grouped_id,
                         sent_at = EXCLUDED.sent_at,
                         text = EXCLUDED.text,
                         sender_id = EXCLUDED.sender_id,
                         forward_metadata = EXCLUDED.forward_metadata,
                         download_state = CASE
                           WHEN telegram_messages.download_state = 'downloaded' THEN 'downloaded'
                           ELSE EXCLUDED.download_state END,
                         updated_at = now()
                       RETURNING id"""
                ),
                {
                    "chat_id": chat_id,
                    "message_id": message["message_id"],
                    "grouped_id": message["grouped_id"],
                    "sent_at": message["sent_at"],
                    "text": message["text"],
                    "sender_id": message["sender_id"],
                    "forward_metadata": json.dumps(message["forward_metadata"])
                    if message["forward_metadata"] is not None else None,
                    "download_state": "pending" if has_media else "none",
                },
            ).mappings().one()
            if message["grouped_id"] is not None:
                album_rows.append((int(message["message_id"]), message["grouped_id"], f"group:{message['grouped_id']}"))
            elif has_media:
                album_rows.append((int(message["message_id"]), None, f"message:{message['message_id']}"))
            elif message["text"] and message["text"].strip():
                # A qualifying label can arrive in a later Telegram page/poll than
                # its album. Revisit nearby albums when standalone context changes.
                standalone_text_ids.append(int(message["message_id"]))
            if not has_media:
                continue
            for item in message["media"]:
                media_row = connection.execute(
                    text(
                        """INSERT INTO media_files
                           (telegram_message_id, telegram_media_id, mime_type, storage_key, download_state)
                           VALUES (:message_row_id, :telegram_media_id, :mime_type, :storage_key, 'pending')
                           ON CONFLICT (telegram_message_id, telegram_media_id) DO UPDATE SET
                             updated_at = now()
                           RETURNING id, telegram_media_id, mime_type, storage_key,
                                     download_state, sha256, size_bytes"""
                    ),
                    {
                        "message_row_id": result["id"],
                        "telegram_media_id": item["telegram_media_id"],
                        "mime_type": item["mime_type"],
                        "storage_key": item["storage_key"],
                    },
                ).mappings().one()
                media_to_download.append(
                    {
                        **item,
                        "media_file_id": media_row["id"],
                        "storage_key": media_row["storage_key"],
                        "download_state": media_row["download_state"],
                        "sha256": media_row["sha256"],
                        "size_bytes": media_row["size_bytes"],
                    }
                )
        touched_album_ids: set[int] = set()
        for message_id, grouped_id, album_key in album_rows:
            album = connection.execute(
                text(
                    """INSERT INTO telegram_albums
                       (connection_id, chat_id, album_key, telegram_grouped_id)
                       VALUES (1, :chat_id, :album_key, :grouped_id)
                       ON CONFLICT (connection_id, chat_id, album_key) DO UPDATE SET
                         telegram_grouped_id = EXCLUDED.telegram_grouped_id,
                         updated_at = now()
                       RETURNING id"""
                ),
                {"chat_id": chat_id, "album_key": album_key, "grouped_id": grouped_id},
            ).mappings().one()
            album_id = int(album["id"])
            touched_album_ids.add(album_id)
            connection.execute(
                text(
                    """UPDATE telegram_messages SET album_id = :album_id, updated_at = now()
                       WHERE connection_id = 1 AND chat_id = :chat_id AND message_id = :message_id"""
                ),
                {"album_id": album_id, "chat_id": chat_id, "message_id": message_id},
            )
        if standalone_text_ids:
            nearby_album_ids = connection.execute(
                text(
                    """SELECT DISTINCT a.id
                       FROM telegram_albums a
                       JOIN telegram_messages member ON member.album_id = a.id
                       WHERE a.connection_id = 1 AND a.chat_id = :chat_id
                         AND EXISTS (
                             SELECT 1 FROM unnest(CAST(:message_ids AS BIGINT[])) AS context(message_id)
                             JOIN telegram_messages standalone
                               ON standalone.connection_id = a.connection_id
                              AND standalone.chat_id = a.chat_id
                              AND standalone.message_id = context.message_id
                             WHERE abs(standalone.message_id - member.message_id) <= 3
                               AND standalone.sent_at BETWEEN member.sent_at - interval '5 minutes'
                                                          AND member.sent_at + interval '5 minutes'
                         )"""
                ),
                {"chat_id": chat_id, "message_ids": standalone_text_ids},
            ).scalars().all()
            touched_album_ids.update(int(album_id) for album_id in nearby_album_ids)
        for album_id in touched_album_ids:
            _rebuild_album_label(connection, album_id)
    return media_to_download


def _rebuild_album_label(connection, album_id: int) -> None:
    album = connection.execute(
        text("SELECT id, chat_id, album_key, telegram_grouped_id FROM telegram_albums WHERE id = :id"),
        {"id": album_id},
    ).mappings().one()
    members = connection.execute(
        text(
            """SELECT message_id, sent_at, text FROM telegram_messages
               WHERE album_id = :album_id ORDER BY message_id"""
        ),
        {"album_id": album_id},
    ).mappings().all()
    if not members:
        return

    first_id, last_id = int(members[0]["message_id"]), int(members[-1]["message_id"])
    first_at, last_at = members[0]["sent_at"], members[-1]["sent_at"]
    captions = [
        {"text": row["text"].strip(), "message_id": int(row["message_id"]), "kind": "album_caption"}
        for row in members if row["text"] and row["text"].strip()
    ]
    nearby = connection.execute(
        text(
            """SELECT message_id, sent_at, text FROM telegram_messages m
               WHERE connection_id = 1 AND chat_id = :chat_id
                 AND album_id IS NULL AND grouped_id IS NULL
                 AND text IS NOT NULL AND btrim(text) <> ''
                 AND message_id BETWEEN :low_id AND :high_id
                 AND ((message_id < :first_id AND sent_at >= :first_at - interval '5 minutes'
                       AND sent_at <= :first_at)
                   OR (message_id > :last_id AND sent_at <= :last_at + interval '5 minutes'
                       AND sent_at >= :last_at))
                 AND NOT EXISTS (
                     SELECT 1 FROM media_files f WHERE f.telegram_message_id = m.id
                 )
               ORDER BY message_id"""
        ),
        {
            "chat_id": album["chat_id"], "low_id": first_id - 3, "high_id": last_id + 3,
            "first_id": first_id, "last_id": last_id, "first_at": first_at, "last_at": last_at,
        },
    ).mappings().all()
    nearby_items = [
        {"text": row["text"].strip(), "message_id": int(row["message_id"]), "kind": "adjacent_text"}
        for row in nearby
    ]
    evidence = captions + nearby_items

    # Do not claim a nearby message when another receipt album is equally close.
    if nearby_items:
        boundaries = connection.execute(
            text(
                """SELECT DISTINCT a.id FROM telegram_messages m
                   JOIN telegram_albums a ON a.id = m.album_id
                   WHERE m.connection_id = 1 AND m.chat_id = :chat_id
                     AND a.id <> :album_id
                     AND m.message_id BETWEEN :low_id AND :high_id
                     AND (m.grouped_id IS NOT NULL OR
                          EXISTS (SELECT 1 FROM media_files f WHERE f.telegram_message_id = m.id))"""
            ),
            {"chat_id": album["chat_id"], "album_id": album_id, "low_id": first_id - 3, "high_id": last_id + 3},
        ).all()
        if boundaries:
            evidence.extend({"kind": "competing_album"} for _ in boundaries)

    # A caption attached directly to this photo/album is the strongest project
    # signal. Nearby chat messages are context only and must not override it.
    caption_texts = {item["text"] for item in captions if item.get("text")}
    nearby_texts = {item["text"] for item in nearby_items if item.get("text")}
    has_competition = any(item["kind"] == "competing_album" for item in evidence)
    if len(caption_texts) == 1:
        label, source, status = next(iter(caption_texts)), "album_caption", "resolved"
    elif len(caption_texts) > 1:
        label, source, status = None, "none", "needs_review"
    elif not nearby_texts:
        label, source, status = None, "none", "none"
    elif len(nearby_texts) > 1 or has_competition:
        label, source, status = None, "none", "needs_review"
    else:
        label = next(iter(nearby_texts))
        source = "adjacent_text"
        status = "resolved"
    connection.execute(
        text(
            """UPDATE telegram_albums SET label_candidate = :label, label_source = :source,
                   association_status = :status, label_evidence = CAST(:evidence AS JSONB), updated_at = now()
               WHERE id = :id"""
        ),
        {"id": album_id, "label": label, "source": source, "status": status,
         "evidence": json.dumps(evidence, ensure_ascii=False)},
    )
    resolve_album_project(connection, album_id)


def mark_media_downloaded(
    media_file_id: int,
    sha256: str,
    size_bytes: int,
    mime_type: str | None,
    token: UUID,
) -> None:
    with engine.begin() as connection:
        _renew_in_transaction(connection, token)
        connection.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:sha256, 0))"),
            {"sha256": sha256},
        )
        canonical = connection.execute(
            text("""SELECT id FROM media_files WHERE sha256 = :sha256
                   AND id <> :id AND exact_duplicate_of_media_id IS NULL
                   ORDER BY id LIMIT 1 FOR UPDATE"""),
            {"sha256": sha256, "id": media_file_id},
        ).scalar()
        row = connection.execute(
            text(
                """UPDATE media_files
                   SET sha256 = :sha256, size_bytes = :size_bytes, mime_type = COALESCE(:mime_type, mime_type),
                       exact_duplicate_of_media_id = :duplicate_of,
                       download_state = 'downloaded', last_error_code = NULL,
                       downloaded_at = now(), updated_at = now()
                   WHERE id = :id RETURNING telegram_message_id"""
            ),
            {"id": media_file_id, "sha256": sha256, "size_bytes": size_bytes, "mime_type": mime_type,
             "duplicate_of": canonical},
        ).mappings().one()
        connection.execute(
            text("UPDATE telegram_messages SET download_state = 'downloaded', updated_at = now() WHERE id = :id"),
            {"id": row["telegram_message_id"]},
        )
        if canonical is None:
            connection.execute(
                text(
                    """INSERT INTO processing_jobs (media_file_id, job_type, schema_version)
                       VALUES (:media_id, 'extract_receipt', '1')
                       ON CONFLICT (media_file_id, job_type, schema_version) DO NOTHING"""
                ),
                {"media_id": media_file_id},
            )


def mark_media_failed(media_file_id: int, error_code: str, token: UUID) -> None:
    with engine.begin() as connection:
        _renew_in_transaction(connection, token)
        row = connection.execute(
            text(
                """UPDATE media_files
                   SET download_state = 'failed', last_error_code = :error_code, updated_at = now()
                   WHERE id = :id RETURNING telegram_message_id"""
            ),
            {"id": media_file_id, "error_code": error_code},
        ).mappings().one()
        connection.execute(
            text("UPDATE telegram_messages SET download_state = 'failed', updated_at = now() WHERE id = :id"),
            {"id": row["telegram_message_id"]},
        )


def advance_poll_cursor(token: UUID, cursor: int) -> None:
    with engine.begin() as connection:
        result = connection.execute(
            text(
                """UPDATE telegram_sources
                   SET last_message_id = GREATEST(last_message_id, :cursor),
                       poll_lock_expires_at = now() + (:lease_minutes * interval '1 minute'),
                       updated_at = now()
                   WHERE poll_status = 'running' AND poll_lock_token = :token"""
            ),
            {"token": str(token), "cursor": cursor, "lease_minutes": POLL_LEASE_MINUTES},
        )
        if result.rowcount != 1:
            raise PollLeaseLost("Telegram poll lease was lost")


def complete_poll(token: UUID) -> None:
    with engine.begin() as connection:
        result = connection.execute(
            text(
                """UPDATE telegram_sources
                   SET poll_status = 'idle', poll_lock_token = NULL, poll_lock_expires_at = NULL,
                       last_successful_poll_at = now(), next_poll_at = now() +
                         (poll_interval_minutes * interval '1 minute'),
                       last_poll_error_code = NULL, updated_at = now()
                   WHERE poll_status = 'running' AND poll_lock_token = :token"""
            ),
            {"token": str(token)},
        )
        if result.rowcount != 1:
            raise PollLeaseLost("Telegram poll lease was lost")


def fail_poll(token: UUID, error_code: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """UPDATE telegram_sources
                   SET poll_status = 'error', poll_lock_token = NULL, poll_lock_expires_at = NULL,
                       last_poll_error_code = :error_code,
                       next_poll_at = CASE WHEN polling_enabled THEN now() + interval '5 minutes' ELSE NULL END,
                       updated_at = now()
                   WHERE poll_lock_token = :token"""
            ),
            {"token": str(token), "error_code": error_code},
        )


def _renew_in_transaction(connection, token: UUID) -> None:
    result = connection.execute(
        text(
            """UPDATE telegram_sources
               SET poll_lock_expires_at = now() + (:lease_minutes * interval '1 minute'),
                   updated_at = now()
               WHERE poll_status = 'running' AND poll_lock_token = :token"""
        ),
        {"token": str(token), "lease_minutes": POLL_LEASE_MINUTES},
    )
    if result.rowcount != 1:
        raise PollLeaseLost("Telegram poll lease was lost")


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None
