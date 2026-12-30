"""Canonical project discovery and media-assignment persistence."""

from __future__ import annotations

import re
import logging
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import text

from shared.audit import engine
from shared.config import settings
from shared.text_project_match import extract_labels, project_name_without_labels

logger = logging.getLogger("receipt_inbox.projects")


class ProjectStoreError(ValueError):
    def __init__(self, code: str, status_code: int = 400):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


def add_receipt_label(source_type: str, receipt_id: int, value: str) -> None:
    label = re.sub(r"\s+", " ", value).strip()
    if not label or len(label) > 80 or "(" in label or ")" in label:
        raise ProjectStoreError("invalid_receipt_label", 422)
    tables = {"image": "media_files", "text": "text_receipts", "client_payment": "client_payments"}
    table = tables.get(source_type)
    if not table:
        raise ProjectStoreError("receipt_not_found", 404)
    with engine.begin() as connection:
        project_field = ("COALESCE((SELECT project_id FROM receipt_reviews WHERE media_file_id=:id), project_id)"
                         if source_type == "image" else "project_id")
        row = connection.execute(text(f"SELECT {project_field} AS project_id, receipt_labels, receipt_labels_override FROM {table} WHERE id = :id FOR UPDATE"), {"id": receipt_id}).mappings().first()
        if not row:
            raise ProjectStoreError("receipt_not_found", 404)
        column = "receipt_labels_override" if row["receipt_labels_override"] is not None else "receipt_labels"
        if not any(existing.strip().lower() == label.lower() for existing in row[column]):
            connection.execute(text(f"UPDATE {table} SET {column} = array_append({column}, :label) WHERE id = :id"), {"id": receipt_id, "label": label})
        label_id = connection.execute(text("""INSERT INTO bot_labels (name, normalized_name)
            VALUES (:label, :normalized) ON CONFLICT (normalized_name) DO UPDATE
            SET normalized_name = EXCLUDED.normalized_name RETURNING id"""),
            {"label": label, "normalized": label.lower()}).scalar_one()
        if row["project_id"] is not None:
            connection.execute(text("""INSERT INTO bot_project_labels (project_id, label_id)
                VALUES (:project_id, :label_id) ON CONFLICT DO NOTHING"""),
                {"project_id": row["project_id"], "label_id": label_id})


def edit_receipt_label(source_type: str, receipt_id: int, old_label: str, replacement: str | None) -> None:
    """Change the effective labels of one receipt without changing Telegram source text."""
    tables = {"image": "media_files", "text": "text_receipts", "client_payment": "client_payments"}
    table = tables.get(source_type)
    if not table:
        raise ProjectStoreError("receipt_not_found", 404)
    old_label = re.sub(r"\s+", " ", old_label).strip()
    if not old_label:
        raise ProjectStoreError("invalid_receipt_label", 422)
    if replacement is not None:
        replacement = re.sub(r"\s+", " ", replacement).strip()
        if not replacement or len(replacement) > 80 or "(" in replacement or ")" in replacement:
            raise ProjectStoreError("invalid_receipt_label", 422)
    if source_type == "image":
        query = """SELECT item.receipt_labels, item.receipt_labels_override,
                   COALESCE(review.project_id, item.project_id) AS project_id,
                   concat_ws(' ', message.text, album.label_candidate, project.name) AS label_context
                   FROM media_files item JOIN telegram_messages message ON message.id=item.telegram_message_id
                   LEFT JOIN receipt_reviews review ON review.media_file_id=item.id
                   LEFT JOIN telegram_albums album ON album.id=message.album_id
                   LEFT JOIN projects project ON project.id=COALESCE(review.project_id, item.project_id)
                   WHERE item.id=:id FOR UPDATE OF item"""
    else:
        query = f"""SELECT item.receipt_labels, item.receipt_labels_override, item.project_id,
                    concat_ws(' ', message.text, project.name) AS label_context
                    FROM {table} item JOIN telegram_messages message ON message.id=item.telegram_message_row_id
                    LEFT JOIN projects project ON project.id=item.project_id
                    WHERE item.id=:id FOR UPDATE OF item"""
    with engine.begin() as connection:
        row = connection.execute(text(query), {"id": receipt_id}).mappings().first()
        if not row:
            raise ProjectStoreError("receipt_not_found", 404)
        source = row["receipt_labels_override"]
        if source is None:
            source = extract_labels(" ".join(f"({label})" for label in row["receipt_labels"]) + " " + (row["label_context"] or ""))
        current = list(source)
        if not any(label.casefold() == old_label.casefold() for label in current):
            raise ProjectStoreError("receipt_label_not_found", 409)
        updated = [label for label in current if label.casefold() != old_label.casefold()]
        if replacement is not None and not any(label.casefold() == replacement.casefold() for label in updated):
            updated.append(replacement)
        connection.execute(text(f"UPDATE {table} SET receipt_labels_override=:labels WHERE id=:id"),
                           {"labels": updated, "id": receipt_id})
        if replacement is not None:
            label_id = connection.execute(text("""INSERT INTO bot_labels(name, normalized_name)
                VALUES (:label,:normalized) ON CONFLICT (normalized_name) DO UPDATE
                SET normalized_name=EXCLUDED.normalized_name RETURNING id"""),
                {"label": replacement, "normalized": replacement.lower()}).scalar_one()
            if row["project_id"] is not None:
                connection.execute(text("""INSERT INTO bot_project_labels(project_id,label_id)
                    VALUES (:project_id,:label_id) ON CONFLICT DO NOTHING"""),
                    {"project_id": row["project_id"], "label_id": label_id})


def normalize_project_label(value: str) -> str:
    return re.sub(r"\s+", " ", value, flags=re.UNICODE).strip().casefold()


def _validated_name(value: str) -> tuple[str, str]:
    name = value.strip()
    normalized = normalize_project_label(name)
    if not normalized or len(name) > 120:
        raise ProjectStoreError("invalid_project_name")
    return name, normalized


def resolve_album_project(connection, album_id: int) -> None:
    """Resolve only explicit, unambiguous Telegram text; never use OCR/model guesses."""
    album = connection.execute(
        text(
            """SELECT id, chat_id, label_candidate, label_source, association_status, label_evidence
               FROM telegram_albums WHERE id = :id FOR UPDATE"""
        ),
        {"id": album_id},
    ).mappings().one()
    if album["association_status"] == "resolved" and album["label_candidate"]:
        try:
            _, normalized_label = _validated_name(project_name_without_labels(album["label_candidate"]))
        except ProjectStoreError:
            normalized_label = None
        if normalized_label and connection.execute(
            text("SELECT 1 FROM projects WHERE normalized_name = :normalized AND is_archived = TRUE"),
            {"normalized": normalized_label},
        ).first():
            # Archived projects keep their existing receipts but do not receive newly imported ones.
            return
    connection.execute(
        text(
            """UPDATE media_files SET project_id = NULL, project_assignment_source = NULL,
                      updated_at = now()
               WHERE project_assignment_source = 'telegram_label'
                 AND telegram_message_id IN (SELECT id FROM telegram_messages WHERE album_id = :album_id)"""
        ),
        {"album_id": album_id},
    )
    if album["association_status"] != "resolved" or not album["label_candidate"]:
        return

    try:
        name, normalized = _validated_name(project_name_without_labels(album["label_candidate"]))
    except ProjectStoreError:
        # Keep an oversized caption visible in context, but do not fail or block polling.
        return
    # Serialize a given normalized label across concurrent ingestion and reviewer writes.
    connection.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:label, 0))"), {"label": normalized})
    if connection.execute(text("SELECT 1 FROM deleted_project_labels WHERE normalized_name = :label"), {"label": normalized}).first():
        return
    match = connection.execute(
        text(
            "SELECT id FROM projects WHERE normalized_name = :normalized LIMIT 1"
        ),
        {"normalized": normalized},
    ).first()
    outcome = "matched"
    if match:
        project_id = int(match[0])
    else:
        row = connection.execute(
            text(
                """INSERT INTO projects (name, normalized_name, created_from)
                   VALUES (:name, :normalized, 'telegram_label') RETURNING id"""
            ),
            {"name": name, "normalized": normalized},
        ).mappings().one()
        project_id = int(row["id"])
        outcome = "created"

    evidence = album["label_evidence"] or []
    if isinstance(evidence, str):
        import json
        evidence = json.loads(evidence)
    source_message_id = next(
        (
            item.get("message_id") for item in evidence
            if item.get("text", "").strip() == album["label_candidate"].strip()
        ),
        None,
    )
    connection.execute(
        text(
            """INSERT INTO project_label_events
                   (project_id, album_id, chat_id, source_message_id, source_label, outcome)
               VALUES (:project_id, :album_id, :chat_id, :source_message_id, :label, :outcome)
               ON CONFLICT (album_id, project_id, source_label, outcome) DO NOTHING"""
        ),
        {"project_id": project_id, "album_id": album_id, "chat_id": album["chat_id"],
         "source_message_id": source_message_id, "label": album["label_candidate"], "outcome": outcome},
    )
    connection.execute(
        text(
            """UPDATE media_files SET project_id = :project_id,
                      project_assignment_source = 'telegram_label', updated_at = now()
               WHERE telegram_message_id IN (SELECT id FROM telegram_messages WHERE album_id = :album_id)
                 AND (project_id IS NULL OR project_assignment_source = 'telegram_label')"""
        ),
        {"project_id": project_id, "album_id": album_id},
    )


def list_projects() -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """SELECT p.id, p.name, p.created_from, p.created_at, p.is_archived,
                          count(DISTINCT m.id) AS media_receipt_count,
                          count(DISTINCT tr.id) AS text_receipt_count
                   FROM projects p
                   LEFT JOIN media_files m ON m.project_id = p.id
                   LEFT JOIN text_receipts tr ON tr.project_id = p.id AND tr.status = 'confirmed'
                   GROUP BY p.id ORDER BY p.name"""
            )
        ).mappings().all()
    return [
        {"id": int(row["id"]), "name": row["name"], "created_from": row["created_from"],
         "created_at": row["created_at"].isoformat(),
         "is_archived": bool(row["is_archived"]),
         "receipt_count": int(row["media_receipt_count"]) + int(row["text_receipt_count"])}
        for row in rows
    ]


def list_project_receipts(
    project_id: int,
    limit: int = 100,
    offset: int = 0,
    date_from: date | None = None,
    date_to: date | None = None,
    date_basis: str = "message",
    label: str | None = None,
) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        if not connection.execute(text("SELECT 1 FROM projects WHERE id = :id"), {"id": project_id}).first():
            raise ProjectStoreError("project_not_found", 404)
        rows = connection.execute(
            text(
                """SELECT * FROM (
                       SELECT media.id AS media_id, NULL::BIGINT AS text_receipt_id,
                              NULL::BIGINT AS client_payment_id,
                              NULL::TEXT AS payment_kind,
                              media.id AS sort_id, 'image'::TEXT AS source_type,
                              message.message_id, message.sent_at, message.sender_id,
                              COALESCE(review.receipt_date, extraction.receipt_date) AS receipt_date,
                              COALESCE(review.payable_total, extraction.payable_total) AS payable_total,
                              COALESCE(review.currency, extraction.currency) AS currency,
                              CASE
                                WHEN media.exact_duplicate_of_media_id IS NOT NULL OR review.status = 'duplicate'
                                  THEN 'duplicate'
                                WHEN EXISTS (SELECT 1 FROM receipt_duplicate_matches dup_match
                                             WHERE dup_match.status = 'possible'
                                               AND media.id IN (dup_match.candidate_media_id, dup_match.matched_media_id))
                                  THEN 'possible_duplicate'
                                ELSE COALESCE(review.status, 'pending')
                              END AS status,
                              COALESCE(review.payment_mark, extraction.payment_mark) AS payment_mark,
                              media.download_state, job.status AS job_status, extraction.extraction_model,
                              extraction.receipt_breakdown,
                              COALESCE(review.project_id, media.project_id) AS project_id,
                              message.text AS source_text,
                              concat_ws(' ', message.text, album.label_candidate, project.name) AS label_context,
                              media.receipt_labels, media.receipt_labels_override
                       FROM media_files media
                       JOIN telegram_messages message ON message.id = media.telegram_message_id
                       LEFT JOIN receipt_reviews review ON review.media_file_id = media.id
                       LEFT JOIN telegram_albums album ON album.id = message.album_id
                       JOIN projects project ON project.id = COALESCE(review.project_id, media.project_id)
                       LEFT JOIN LATERAL (
                           SELECT candidate.receipt_date, candidate.payable_total, candidate.currency,
                                  candidate.payment_mark, candidate.model AS extraction_model,
                                  candidate.receipt_breakdown
                           FROM receipt_extractions candidate
                           WHERE candidate.media_file_id = media.id ORDER BY candidate.created_at DESC LIMIT 1
                       ) extraction ON true
                       LEFT JOIN processing_jobs job ON job.media_file_id = media.id AND job.job_type = 'extract_receipt'
                       WHERE COALESCE(review.project_id, media.project_id) = :project_id
                       UNION ALL
                       SELECT NULL::BIGINT AS media_id, receipt.id AS text_receipt_id,
                              NULL::BIGINT AS client_payment_id,
                              NULL::TEXT AS payment_kind,
                              receipt.id AS sort_id, 'text'::TEXT AS source_type,
                              message.message_id, message.sent_at, message.sender_id, receipt.receipt_date,
                              receipt.payable_total, receipt.currency, receipt.status,
                              receipt.payment_mark, 'none'::TEXT AS download_state,
                              'completed'::TEXT AS job_status, NULL::TEXT AS extraction_model,
                              '[]'::JSONB AS receipt_breakdown,
                              receipt.project_id, message.text AS source_text,
                              concat_ws(' ', message.text, project.name) AS label_context, receipt.receipt_labels, receipt.receipt_labels_override
                       FROM text_receipts receipt
                       JOIN telegram_messages message ON message.id = receipt.telegram_message_row_id
                       JOIN projects project ON project.id = receipt.project_id
                       WHERE receipt.project_id = :project_id
                   ) receipts
                   WHERE (CAST(:label AS TEXT) IS NULL OR CASE WHEN receipt_labels_override IS NOT NULL THEN EXISTS (
                          SELECT 1 FROM unnest(receipt_labels_override) AS overridden_label
                          WHERE lower(btrim(overridden_label)) = lower(btrim(CAST(:label AS TEXT)))) ELSE (EXISTS (
                          SELECT 1 FROM unnest(receipt_labels) AS stored_label
                          WHERE lower(btrim(stored_label)) = lower(btrim(CAST(:label AS TEXT)))) OR EXISTS (
                          SELECT 1 FROM regexp_matches(label_context, '\\(([^()]*)\\)', 'g') AS found
                          WHERE lower(btrim(found[1])) = lower(btrim(CAST(:label AS TEXT))))) END)
                     AND (CAST(:date_from AS DATE) IS NULL OR
                          CASE WHEN :date_basis = 'receipt' THEN receipt_date
                               ELSE (sent_at AT TIME ZONE 'Europe/Kyiv')::DATE END >= CAST(:date_from AS DATE))
                     AND (CAST(:date_to AS DATE) IS NULL OR
                          CASE WHEN :date_basis = 'receipt' THEN receipt_date
                               ELSE (sent_at AT TIME ZONE 'Europe/Kyiv')::DATE END <= CAST(:date_to AS DATE))
                   ORDER BY sent_at DESC, sort_id DESC LIMIT :fetch_limit OFFSET 0"""
            ),
            {"project_id": project_id, "date_from": date_from, "date_to": date_to, "date_basis": date_basis, "label": label or None,
             "fetch_limit": max(1, min(limit, 501) + max(0, offset))},
        ).mappings().all()
        payment_rows = connection.execute(
            text("""SELECT NULL::BIGINT AS media_id, NULL::BIGINT AS text_receipt_id,
                          payment.id AS client_payment_id, payment.payment_kind,
                          payment.id AS sort_id, 'client_payment'::TEXT AS source_type,
                          message.message_id, message.sent_at, message.sender_id,
                          payment.payment_date AS receipt_date, payment.amount AS payable_total,
                          payment.currency, payment.status, NULL::TEXT AS payment_mark,
                          'none'::TEXT AS download_state, 'completed'::TEXT AS job_status,
                          NULL::TEXT AS extraction_model, '[]'::JSONB AS receipt_breakdown,
                          payment.project_id, message.text AS source_text,
                          concat_ws(' ', message.text, project.name) AS label_context, payment.receipt_labels, payment.receipt_labels_override
                   FROM client_payments payment
                   JOIN telegram_messages message ON message.id = payment.telegram_message_row_id
                   JOIN projects project ON project.id = payment.project_id
                   WHERE payment.project_id = :project_id
                     AND (CAST(:label AS TEXT) IS NULL OR CASE WHEN payment.receipt_labels_override IS NOT NULL THEN EXISTS (
                          SELECT 1 FROM unnest(payment.receipt_labels_override) AS overridden_label
                          WHERE lower(btrim(overridden_label)) = lower(btrim(CAST(:label AS TEXT)))) ELSE (EXISTS (
                          SELECT 1 FROM unnest(payment.receipt_labels) AS stored_label
                          WHERE lower(btrim(stored_label)) = lower(btrim(CAST(:label AS TEXT)))) OR EXISTS (
                          SELECT 1 FROM regexp_matches(concat_ws(' ', message.text, project.name), '\\(([^()]*)\\)', 'g') AS found
                          WHERE lower(btrim(found[1])) = lower(btrim(CAST(:label AS TEXT))))) END)
                     AND (CAST(:date_from AS DATE) IS NULL OR
                          CASE WHEN :date_basis = 'receipt' THEN payment.payment_date
                               ELSE (message.sent_at AT TIME ZONE 'Europe/Kyiv')::DATE END >= CAST(:date_from AS DATE))
                     AND (CAST(:date_to AS DATE) IS NULL OR
                          CASE WHEN :date_basis = 'receipt' THEN payment.payment_date
                               ELSE (message.sent_at AT TIME ZONE 'Europe/Kyiv')::DATE END <= CAST(:date_to AS DATE))
                   ORDER BY message.sent_at DESC, payment.id DESC LIMIT :fetch_limit"""),
            {"project_id": project_id, "date_from": date_from, "date_to": date_to, "date_basis": date_basis, "label": label or None,
             "fetch_limit": max(1, min(limit, 501) + max(0, offset))},
        ).mappings().all()
        rows = sorted([*rows, *payment_rows], key=lambda row: (row["sent_at"], row["sort_id"]), reverse=True)
        rows = rows[max(0, offset):max(0, offset) + max(1, min(limit, 501))]
    return [
        {"media_id": int(row["media_id"]) if row["media_id"] is not None else None,
         "text_receipt_id": int(row["text_receipt_id"]) if row["text_receipt_id"] is not None else None,
         "client_payment_id": int(row["client_payment_id"]) if row["client_payment_id"] is not None else None,
         "payment_kind": row["payment_kind"],
         "source_type": row["source_type"], "source_text": row["source_text"],
         "message_id": int(row["message_id"]),
         "sent_at": row["sent_at"].isoformat(),
         "sender_id": row["sender_id"],
         "receipt_date": row["receipt_date"].isoformat() if row["receipt_date"] else None,
         "payable_total": str(row["payable_total"]) if row["payable_total"] is not None else None,
         "currency": row["currency"].strip() if row["currency"] else None,
         "status": row["status"], "payment_mark": row["payment_mark"],
         "download_state": row["download_state"],
         "extraction_status": row["job_status"] if row["job_status"] in {"queued", "processing", "retry_wait"}
             else ("extracted" if row["source_type"] == "image" and row["extraction_model"] else
                   ("extracted" if row["source_type"] == "text" else row["job_status"] or row["download_state"])),
         "receipt_breakdown": row["receipt_breakdown"] or [],
         "labels": extract_labels(" ".join(f"({label})" for label in (row["receipt_labels_override"] if row["receipt_labels_override"] is not None else row["receipt_labels"])) + ("" if row["receipt_labels_override"] is not None else " " + (row["label_context"] or "")))}
        for row in rows
    ]


def create_project(value: str) -> dict[str, Any]:
    name, normalized = _validated_name(value)
    with engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:label, 0))"), {"label": normalized})
        _assert_label_available(connection, normalized)
        connection.execute(text("DELETE FROM deleted_project_labels WHERE normalized_name = :label"), {"label": normalized})
        row = connection.execute(
            text("INSERT INTO projects (name, normalized_name) VALUES (:name, :normalized) RETURNING id, name"),
            {"name": name, "normalized": normalized},
        ).mappings().one()
    return {"id": int(row["id"]), "name": row["name"]}


def rename_project(project_id: int, value: str) -> dict[str, Any]:
    name, normalized = _validated_name(value)
    with engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:label, 0))"), {"label": normalized})
        _assert_label_available(connection, normalized, exclude_project_id=project_id)
        connection.execute(text("DELETE FROM deleted_project_labels WHERE normalized_name = :label"), {"label": normalized})
        row = connection.execute(
            text("UPDATE projects SET name = :name, normalized_name = :normalized, updated_at = now() WHERE id = :id RETURNING id, name"),
            {"id": project_id, "name": name, "normalized": normalized},
        ).mappings().first()
        if not row:
            raise ProjectStoreError("project_not_found", 404)
    return {"id": int(row["id"]), "name": row["name"]}


def set_project_archived(project_id: int, is_archived: bool) -> dict[str, Any]:
    with engine.begin() as connection:
        row = connection.execute(
            text("""UPDATE projects SET is_archived = :is_archived,
                       archived_at = CASE WHEN :is_archived THEN COALESCE(archived_at, now()) ELSE NULL END,
                       updated_at = now() WHERE id = :id
                   RETURNING id, name, is_archived"""),
            {"id": project_id, "is_archived": is_archived},
        ).mappings().first()
        if not row:
            raise ProjectStoreError("project_not_found", 404)
    return {"id": int(row["id"]), "name": row["name"], "is_archived": bool(row["is_archived"])}


def delete_project(project_id: int) -> dict[str, Any]:
    """Delete a project, its receipt records, and associated original image files."""
    storage_keys: list[str] = []
    freed_bytes = 0
    deleted_text_receipts = 0
    deleted_client_payments = 0
    deleted_source_messages = 0
    with engine.begin() as connection:
        project = connection.execute(text("SELECT normalized_name FROM projects WHERE id = :id"), {"id": project_id}).mappings().first()
        if not project:
            raise ProjectStoreError("project_not_found", 404)
        label = project["normalized_name"]
        connection.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:label, 0))"), {"label": label})
        project = connection.execute(text("SELECT normalized_name FROM projects WHERE id = :id FOR UPDATE"), {"id": project_id}).mappings().first()
        if not project:
            raise ProjectStoreError("project_not_found", 404)
        if project["normalized_name"] != label:
            raise ProjectStoreError("project_changed", 409)
        connection.execute(text("INSERT INTO deleted_project_labels (normalized_name) VALUES (:label) ON CONFLICT (normalized_name) DO UPDATE SET deleted_at = now()"), {"label": project["normalized_name"]})
        media_rows = connection.execute(
            text("""SELECT media.id, media.storage_key
                   FROM media_files media
                   LEFT JOIN receipt_reviews review ON review.media_file_id = media.id
                   WHERE COALESCE(review.project_id, media.project_id) = :id
                   FOR UPDATE OF media"""), {"id": project_id}
        ).mappings().all()
        media_ids = [int(row["id"]) for row in media_rows]
        storage_keys = [row["storage_key"] for row in media_rows]
        source_message_ids = [int(row[0]) for row in connection.execute(
            text("""SELECT DISTINCT message.id
                   FROM telegram_messages message
                   LEFT JOIN media_files media ON media.telegram_message_id = message.id
                   LEFT JOIN receipt_reviews review ON review.media_file_id = media.id
                   WHERE COALESCE(review.project_id, media.project_id) = :id
                      OR EXISTS (SELECT 1 FROM text_receipts receipt
                                 WHERE receipt.telegram_message_row_id = message.id AND receipt.project_id = :id)
                      OR EXISTS (SELECT 1 FROM client_payments payment
                                 WHERE payment.telegram_message_row_id = message.id AND payment.project_id = :id)"""),
            {"id": project_id},
        ).all()]
        if media_ids:
            # Exact duplicate rows may point at an image being removed.
            connection.execute(
                text("UPDATE media_files SET exact_duplicate_of_media_id = NULL WHERE exact_duplicate_of_media_id = ANY(:ids)"),
                {"ids": media_ids},
            )
            connection.execute(text("DELETE FROM media_files WHERE id = ANY(:ids)"), {"ids": media_ids})
        deleted_text_receipts = connection.execute(
            text("DELETE FROM text_receipts WHERE project_id = :id"), {"id": project_id}
        ).rowcount or 0
        deleted_client_payments = connection.execute(
            text("DELETE FROM client_payments WHERE project_id = :id"), {"id": project_id}
        ).rowcount or 0
        if source_message_ids:
            deletable_messages = connection.execute(
                text("""SELECT message.id, message.connection_id, message.chat_id, message.message_id
                       FROM telegram_messages message
                       WHERE message.id = ANY(:ids)
                         AND NOT EXISTS (SELECT 1 FROM media_files media WHERE media.telegram_message_id = message.id)
                         AND NOT EXISTS (SELECT 1 FROM text_receipts receipt WHERE receipt.telegram_message_row_id = message.id)
                         AND NOT EXISTS (SELECT 1 FROM client_payments payment WHERE payment.telegram_message_row_id = message.id)
                       FOR UPDATE"""),
                {"ids": source_message_ids},
            ).mappings().all()
            if deletable_messages:
                connection.execute(
                    text("""INSERT INTO deleted_telegram_messages (connection_id, chat_id, message_id)
                           VALUES (:connection_id, :chat_id, :message_id)
                           ON CONFLICT DO NOTHING"""),
                    [{"connection_id": row["connection_id"], "chat_id": row["chat_id"], "message_id": row["message_id"]}
                     for row in deletable_messages],
                )
                deleted_source_messages = connection.execute(
                    text("DELETE FROM telegram_messages WHERE id = ANY(:ids)"),
                    {"ids": [int(row["id"]) for row in deletable_messages]},
                ).rowcount or 0
        connection.execute(text("DELETE FROM project_label_events WHERE project_id = :id"), {"id": project_id})
        row = connection.execute(
            text("DELETE FROM projects WHERE id = :id RETURNING id, name"), {"id": project_id}
        ).mappings().first()
        if not row:
            raise ProjectStoreError("project_not_found", 404)
    root = Path(settings.media_root).resolve()
    deleted_files = 0
    cleanup_failed_files = 0
    for storage_key in storage_keys:
        path = (root / storage_key).resolve()
        if root not in path.parents:
            logger.warning("Skip unsafe media cleanup path for deleted project %s", project_id)
            continue
        try:
            exists = path.is_file()
            size_bytes = path.stat().st_size if exists else 0
            path.unlink(missing_ok=True)
            deleted_files += int(exists)
            if size_bytes:
                freed_bytes += size_bytes
        except OSError as exc:
            cleanup_failed_files += 1
            logger.warning("Could not remove receipt media for deleted project %s (%s)", project_id, type(exc).__name__)
    return {"id": int(row["id"]), "name": row["name"], "deleted_image_receipts": len(media_ids),
            "deleted_text_receipts": int(deleted_text_receipts),
            "deleted_client_payments": int(deleted_client_payments),
            "deleted_source_messages": int(deleted_source_messages),
            "deleted_files": deleted_files,
            "cleanup_failed_files": cleanup_failed_files, "freed_bytes": freed_bytes}


def delete_unassigned_media(media_id: int) -> None:
    """Permanently remove one unassigned image and keep Telegram polling from restoring it."""
    with engine.begin() as connection:
        row = connection.execute(
            text("""SELECT media.storage_key, message.connection_id, message.chat_id, message.message_id
                   FROM media_files media
                   JOIN telegram_messages message ON message.id = media.telegram_message_id
                   LEFT JOIN receipt_reviews review ON review.media_file_id = media.id
                   WHERE media.id = :id AND media.project_id IS NULL AND review.project_id IS NULL
                   FOR UPDATE OF media"""),
            {"id": media_id},
        ).mappings().first()
        if not row:
            exists = connection.execute(text("SELECT 1 FROM media_files WHERE id = :id"), {"id": media_id}).first()
            raise ProjectStoreError("media_not_found" if not exists else "media_already_assigned", 404 if not exists else 409)
        connection.execute(
            text("UPDATE media_files SET exact_duplicate_of_media_id = NULL WHERE exact_duplicate_of_media_id = :id"),
            {"id": media_id},
        )
        connection.execute(
            text("""INSERT INTO deleted_telegram_messages (connection_id, chat_id, message_id)
                   VALUES (:connection_id, :chat_id, :message_id) ON CONFLICT DO NOTHING"""),
            {"connection_id": row["connection_id"], "chat_id": row["chat_id"], "message_id": row["message_id"]},
        )
        connection.execute(text("DELETE FROM media_files WHERE id = :id"), {"id": media_id})

    root = Path(settings.media_root).resolve()
    path = (root / row["storage_key"]).resolve()
    if root not in path.parents:
        logger.warning("Skip unsafe media cleanup path for deleted image %s", media_id)
        return
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        logger.warning("Could not remove deleted image %s (%s)", media_id, type(exc).__name__)


def list_unassigned_media(limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """SELECT f.id AS media_id, f.mime_type, f.size_bytes, f.download_state,
                          m.message_id, m.sent_at, m.text, m.chat_id, m.sender_id, a.id AS album_id,
                          a.telegram_grouped_id AS grouped_id,
                          a.label_candidate, a.association_status, a.label_evidence
                   FROM media_files f JOIN telegram_messages m ON m.id = f.telegram_message_id
                   LEFT JOIN telegram_albums a ON a.id = m.album_id
                   WHERE f.project_id IS NULL
                   ORDER BY m.sent_at DESC, f.id DESC LIMIT :limit OFFSET :offset"""
            ),
            {"limit": max(1, min(limit, 501)), "offset": max(0, offset)},
        ).mappings().all()
    return [
        {"media_id": int(row["media_id"]), "mime_type": row["mime_type"], "size_bytes": row["size_bytes"],
         "download_state": row["download_state"], "message_id": int(row["message_id"]),
         "sent_at": row["sent_at"].isoformat(), "text": row["text"], "chat_id": row["chat_id"],
         "sender_id": row["sender_id"], "album_id": row["album_id"],
         "grouped_id": row["grouped_id"], "label_candidate": row["label_candidate"],
         "association_status": row["association_status"], "label_evidence": row["label_evidence"] or []}
        for row in rows
    ]


def list_unassigned_text_messages(limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """SELECT message.id AS message_row_id, message.message_id, message.sent_at, message.sender_id, message.text,
                          analysis.state AS analysis_state, analysis.classification,
                          analysis.confidence, analysis.amount_candidate, analysis.project_label,
                          analysis.evidence_text, analysis.error_code, analysis.client_payment_kind
                   FROM telegram_messages message
                   LEFT JOIN text_message_analyses analysis ON analysis.telegram_message_row_id = message.id
                   WHERE message.connection_id = 1 AND message.triage_status = 'pending'
                     AND message.album_id IS NULL AND message.text IS NOT NULL AND btrim(message.text) <> ''
                     AND NOT EXISTS (SELECT 1 FROM media_files media
                                     WHERE media.telegram_message_id = message.id)
                     AND NOT EXISTS (
                         SELECT 1 FROM telegram_albums album
                         WHERE album.connection_id = message.connection_id
                           AND album.chat_id = message.chat_id
                           AND album.label_evidence @> jsonb_build_array(
                               jsonb_build_object('message_id', message.message_id)
                           )
                     )
                   ORDER BY message.sent_at DESC, message.id DESC
                   LIMIT :limit OFFSET :offset"""
            ),
            {"limit": max(1, min(limit, 501)), "offset": max(0, offset)},
        ).mappings().all()
    return [
        {"message_row_id": int(row["message_row_id"]), "message_id": int(row["message_id"]),
         "sent_at": row["sent_at"].isoformat(), "sender_id": row["sender_id"], "text": row["text"],
         "analysis_state": row["analysis_state"], "classification": row["classification"],
         "confidence": row["confidence"],
         "suggested_amount": str(row["amount_candidate"]) if row["amount_candidate"] is not None else None,
         "suggested_payment_kind": row["client_payment_kind"],
         "suggested_project": row["project_label"], "analysis_evidence": row["evidence_text"],
         "analysis_error_code": row["error_code"]}
        for row in rows
    ]


def assign_text_message_to_project(
    message_row_id: int, project_id: int, payable_total: Decimal, receipt_date=None
) -> dict[str, Any]:
    amount = Decimal(str(payable_total))
    if not amount.is_finite() or amount < 0:
        raise ProjectStoreError("invalid_receipt_amount", 422)
    with engine.begin() as connection:
        project = connection.execute(
            text("SELECT is_archived FROM projects WHERE id = :id"), {"id": project_id}
        ).first()
        if not project:
            raise ProjectStoreError("project_not_found", 404)
        if project[0]:
            raise ProjectStoreError("project_archived", 409)
        message = connection.execute(
            text("""SELECT sent_at FROM telegram_messages
                   WHERE id = :id AND connection_id = 1 AND triage_status = 'pending'
                     AND album_id IS NULL AND text IS NOT NULL AND btrim(text) <> ''
                     AND NOT EXISTS (SELECT 1 FROM media_files WHERE telegram_message_id = telegram_messages.id)
                     AND NOT EXISTS (
                         SELECT 1 FROM telegram_albums album
                         WHERE album.connection_id = telegram_messages.connection_id
                           AND album.chat_id = telegram_messages.chat_id
                           AND album.label_evidence @> jsonb_build_array(
                               jsonb_build_object('message_id', telegram_messages.message_id)
                           )
                     )
                   FOR UPDATE"""),
            {"id": message_row_id},
        ).first()
        if not message:
            raise ProjectStoreError("text_message_not_found", 404)
        row = connection.execute(
            text("""INSERT INTO text_receipts
                       (telegram_message_row_id, project_id, payable_total, currency, receipt_date,
                        status, payment_mark)
                   VALUES (:message_id, :project_id, :amount, 'UAH', :receipt_date, 'confirmed', 'paid')
                   RETURNING id"""),
            {"message_id": message_row_id, "project_id": project_id, "amount": amount,
             "receipt_date": receipt_date or message[0].date()},
        ).mappings().one()
        connection.execute(
            text("UPDATE telegram_messages SET triage_status = 'added_as_receipt', updated_at = now() WHERE id = :id"),
            {"id": message_row_id},
        )
    return {"id": int(row["id"]), "project_id": project_id, "payable_total": str(amount), "currency": "UAH"}


def assign_text_message_as_client_payment(
    message_row_id: int, project_id: int | None, amount: Decimal, payment_kind: str = "client_payment",
    project_name: str | None = None,
) -> dict[str, Any]:
    normalized_amount = Decimal(str(amount))
    if not normalized_amount.is_finite() or normalized_amount <= 0:
        raise ProjectStoreError("invalid_client_payment_amount", 422)
    if payment_kind not in {"advance", "client_payment"}:
        raise ProjectStoreError("invalid_client_payment_kind", 422)
    with engine.begin() as connection:
        if project_id is None:
            name = " ".join((project_name or "").split())
            normalized = normalize_project_label(name)
            if not normalized or len(name) > 120:
                raise ProjectStoreError("project_required", 422)
            connection.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:label, 0))"), {"label": normalized})
            existing = connection.execute(
                text("SELECT id, is_archived FROM projects WHERE normalized_name = :label"), {"label": normalized}
            ).mappings().first()
            if existing and existing["is_archived"]:
                raise ProjectStoreError("project_archived", 409)
            if existing:
                project_id = int(existing["id"])
            else:
                connection.execute(text("DELETE FROM deleted_project_labels WHERE normalized_name = :label"), {"label": normalized})
                project_id = int(connection.execute(
                    text("INSERT INTO projects (name, normalized_name, created_from) VALUES (:name, :label, 'telegram_text') RETURNING id"),
                    {"name": name, "label": normalized},
                ).scalar_one())
        project = connection.execute(
            text("SELECT is_archived FROM projects WHERE id = :id"), {"id": project_id}
        ).first()
        if not project:
            raise ProjectStoreError("project_not_found", 404)
        if project[0]:
            raise ProjectStoreError("project_archived", 409)
        message = connection.execute(
            text("""SELECT sent_at FROM telegram_messages
                   WHERE id = :id AND connection_id = 1 AND triage_status = 'pending'
                     AND album_id IS NULL AND text IS NOT NULL AND btrim(text) <> ''
                     AND NOT EXISTS (SELECT 1 FROM media_files WHERE telegram_message_id = telegram_messages.id)
                     AND NOT EXISTS (
                         SELECT 1 FROM telegram_albums album
                         WHERE album.connection_id = telegram_messages.connection_id
                           AND album.chat_id = telegram_messages.chat_id
                           AND album.label_evidence @> jsonb_build_array(
                               jsonb_build_object('message_id', telegram_messages.message_id)
                           )
                     )
                   FOR UPDATE"""),
            {"id": message_row_id},
        ).first()
        if not message:
            raise ProjectStoreError("text_message_not_found", 404)
        row = connection.execute(
            text("""INSERT INTO client_payments
                       (telegram_message_row_id, project_id, amount, currency, payment_kind, payment_date)
                   VALUES (:message_id, :project_id, :amount, 'UAH', :payment_kind, :payment_date)
                   RETURNING id"""),
            {"message_id": message_row_id, "project_id": project_id, "amount": normalized_amount,
             "payment_kind": payment_kind, "payment_date": message[0].date()},
        ).mappings().one()
        connection.execute(
            text("UPDATE telegram_messages SET triage_status = 'added_as_client_payment', updated_at = now() WHERE id = :id"),
            {"id": message_row_id},
        )
    return {"id": int(row["id"]), "project_id": project_id,
            "amount": str(normalized_amount), "currency": "UAH", "payment_kind": payment_kind}


def reassign_client_payment_project(payment_id: int, project_id: int) -> dict[str, Any]:
    with engine.begin() as connection:
        project = connection.execute(
            text("SELECT is_archived FROM projects WHERE id = :id"), {"id": project_id}
        ).first()
        if not project:
            raise ProjectStoreError("project_not_found", 404)
        if project[0]:
            raise ProjectStoreError("project_archived", 409)
        row = connection.execute(
            text("""UPDATE client_payments SET project_id = :project_id, updated_at = now()
                   WHERE id = :id RETURNING id, project_id"""),
            {"id": payment_id, "project_id": project_id},
        ).mappings().first()
        if not row:
            raise ProjectStoreError("client_payment_not_found", 404)
    return {"id": int(row["id"]), "project_id": int(row["project_id"])}


def delete_client_payment(payment_id: int) -> None:
    with engine.begin() as connection:
        row = connection.execute(
            text("DELETE FROM client_payments WHERE id = :id RETURNING id"), {"id": payment_id}
        ).first()
        if not row:
            raise ProjectStoreError("client_payment_not_found", 404)


def reassign_text_receipt_project(text_receipt_id: int, project_id: int) -> dict[str, Any]:
    with engine.begin() as connection:
        project = connection.execute(
            text("SELECT is_archived FROM projects WHERE id = :id"), {"id": project_id}
        ).first()
        if not project:
            raise ProjectStoreError("project_not_found", 404)
        if project[0]:
            raise ProjectStoreError("project_archived", 409)
        row = connection.execute(
            text("""UPDATE text_receipts SET project_id = :project_id, updated_at = now()
                   WHERE id = :id RETURNING id, project_id"""),
            {"id": text_receipt_id, "project_id": project_id},
        ).mappings().first()
        if not row:
            raise ProjectStoreError("text_receipt_not_found", 404)
    return {"id": int(row["id"]), "project_id": int(row["project_id"])}


def delete_text_receipt(text_receipt_id: int) -> None:
    with engine.begin() as connection:
        row = connection.execute(
            text("DELETE FROM text_receipts WHERE id = :id RETURNING id"),
            {"id": text_receipt_id},
        ).first()
        if not row:
            raise ProjectStoreError("text_receipt_not_found", 404)


def ignore_text_message(message_row_id: int) -> None:
    with engine.begin() as connection:
        row = connection.execute(
            text("""UPDATE telegram_messages SET triage_status = 'ignored', updated_at = now()
                   WHERE id = :id AND connection_id = 1 AND triage_status = 'pending'
                     AND album_id IS NULL AND text IS NOT NULL AND btrim(text) <> ''
                     AND NOT EXISTS (
                         SELECT 1 FROM telegram_albums album
                         WHERE album.connection_id = telegram_messages.connection_id
                           AND album.chat_id = telegram_messages.chat_id
                           AND album.label_evidence @> jsonb_build_array(
                               jsonb_build_object('message_id', telegram_messages.message_id)
                           )
                     )
                   RETURNING id"""),
            {"id": message_row_id},
        ).first()
        if not row:
            raise ProjectStoreError("text_message_not_found", 404)


def delete_unassigned_text_message(message_row_id: int) -> None:
    with engine.begin() as connection:
        row = connection.execute(
            text("""DELETE FROM telegram_messages message
                   WHERE message.id = :id AND message.connection_id = 1 AND message.triage_status = 'pending'
                     AND message.album_id IS NULL AND message.text IS NOT NULL AND btrim(message.text) <> ''
                     AND NOT EXISTS (SELECT 1 FROM media_files media WHERE media.telegram_message_id = message.id)
                     AND NOT EXISTS (
                         SELECT 1 FROM telegram_albums album
                         WHERE album.connection_id = message.connection_id AND album.chat_id = message.chat_id
                           AND album.label_evidence @> jsonb_build_array(
                               jsonb_build_object('message_id', message.message_id)
                           )
                     )
                   RETURNING message.id"""),
            {"id": message_row_id},
        ).first()
        if not row:
            raise ProjectStoreError("text_message_not_found", 404)


def assign_media_project(media_id: int, project_id: int | None) -> None:
    with engine.begin() as connection:
        if project_id is not None:
            project = connection.execute(text("SELECT is_archived FROM projects WHERE id = :id"), {"id": project_id}).first()
            if not project:
                raise ProjectStoreError("project_not_found", 404)
            if project[0]:
                raise ProjectStoreError("project_archived", 409)
        row = connection.execute(
            text("UPDATE media_files SET project_id = :project_id, project_assignment_source = :source, updated_at = now() WHERE id = :id RETURNING id"),
            {"id": media_id, "project_id": project_id, "source": "reviewer" if project_id is not None else None},
        ).first()
        if not row:
            raise ProjectStoreError("receipt_not_found", 404)


def _assert_label_available(connection, normalized: str, exclude_project_id: int | None = None) -> None:
    row = connection.execute(
        text(
            "SELECT 1 FROM projects WHERE normalized_name = :normalized AND (CAST(:exclude_id AS BIGINT) IS NULL OR id <> :exclude_id) LIMIT 1"
        ),
        {"normalized": normalized, "exclude_id": exclude_project_id},
    ).first()
    if row:
        raise ProjectStoreError("project_name_collision", 409)
