"""Manual receipt corrections, decisions, review history, and private image lookup."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import text

from shared.audit import engine
from shared.config import settings
from shared.receipt_extraction import DOCUMENT_TYPES, KNOWN_CURRENCIES, PAYMENT_MARKS


class ReviewError(ValueError):
    def __init__(self, code: str, status_code: int = 400):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


def list_review_queue(
    limit: int = 100,
    offset: int = 0,
    status: str | None = None,
    query: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    project_id: int | None = None,
) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """SELECT media.id AS media_id, media.mime_type, media.download_state,
                          message.message_id, message.sent_at, message.sender_id, message.text,
                          COALESCE(review.project_id, media.project_id) AS project_id,
                          album.label_candidate, album.association_status,
                          review.status AS review_status, review.payable_total AS reviewed_total,
                          review.currency AS reviewed_currency,
                          extraction.payable_total AS extracted_total, extraction.currency AS extracted_currency,
                          media.exact_duplicate_of_media_id,
                          EXISTS (SELECT 1 FROM receipt_duplicate_matches dup_match
                                  WHERE dup_match.status = 'possible'
                                    AND media.id IN (dup_match.candidate_media_id, dup_match.matched_media_id)) AS has_possible_match,
                          extraction.model AS extraction_model, job.status AS extraction_job_status
                   FROM media_files media
                   JOIN telegram_messages message ON message.id = media.telegram_message_id
                   LEFT JOIN telegram_albums album ON album.id = message.album_id
                   LEFT JOIN receipt_reviews review ON review.media_file_id = media.id
                   LEFT JOIN processing_jobs job ON job.media_file_id = media.id AND job.job_type = 'extract_receipt'
                   LEFT JOIN LATERAL (
                       SELECT candidate.* FROM receipt_extractions candidate
                       WHERE candidate.media_file_id = media.id ORDER BY candidate.created_at DESC LIMIT 1
                   ) extraction ON true
                   WHERE (:status = 'all' OR CASE
                     WHEN media.exact_duplicate_of_media_id IS NOT NULL THEN 'duplicate'
                     WHEN EXISTS (SELECT 1 FROM receipt_duplicate_matches pending_match
                                  WHERE pending_match.status = 'possible'
                                    AND media.id IN (pending_match.candidate_media_id, pending_match.matched_media_id)) THEN 'possible_duplicate'
                     WHEN job.status IN ('queued', 'processing', 'retry_wait') THEN 'processing'
                     ELSE COALESCE(review.status,
                       CASE WHEN extraction.payable_total IS NOT NULL THEN 'extracted' ELSE 'pending' END)
                     END = :status)
                     AND (NOT :has_query OR message.text ILIKE :query_pattern OR album.label_candidate ILIKE :query_pattern
                          OR media.id::text ILIKE :query_pattern OR message.message_id::text ILIKE :query_pattern
                          OR COALESCE(review.payable_total, extraction.payable_total)::text ILIKE :query_pattern)
                     AND (CAST(:date_from AS DATE) IS NULL OR (message.sent_at AT TIME ZONE 'Europe/Kyiv')::DATE >= CAST(:date_from AS DATE))
                     AND (CAST(:date_to AS DATE) IS NULL OR (message.sent_at AT TIME ZONE 'Europe/Kyiv')::DATE <= CAST(:date_to AS DATE))
                     AND (CAST(:project_id AS BIGINT) IS NULL OR COALESCE(review.project_id, media.project_id) = CAST(:project_id AS BIGINT))
                   ORDER BY message.sent_at DESC, media.id DESC LIMIT :limit OFFSET :offset"""
            ),
            {"limit": max(1, min(limit, 501)), "offset": max(0, offset), "status": status or "all",
             "has_query": bool(query and query.strip()),
             "query_pattern": f"%{query.strip()}%" if query and query.strip() else None,
             "date_from": date_from, "date_to": date_to, "project_id": project_id},
        ).mappings().all()
    result = []
    for row in rows:
        total = row["reviewed_total"] if row["review_status"] else row["extracted_total"]
        currency = row["reviewed_currency"] if row["review_status"] else row["extracted_currency"]
        result.append(
            {
                "media_id": int(row["media_id"]), "mime_type": row["mime_type"],
                "download_state": row["download_state"], "message_id": int(row["message_id"]),
                "sent_at": row["sent_at"].isoformat(), "sender_id": row["sender_id"],
                "project_id": int(row["project_id"]) if row["project_id"] is not None else None,
                "source_text": row["text"],
                "chat_label": row["label_candidate"], "association_status": row["association_status"],
                "status": "duplicate" if row["exact_duplicate_of_media_id"] is not None else
                    "possible_duplicate" if row["has_possible_match"] else
                    ("processing" if row["extraction_job_status"] in {"queued", "processing", "retry_wait"} else
                     row["review_status"] or ("extracted" if row["extracted_total"] is not None else "pending")),
                "extraction_status": row["extraction_job_status"] if row["extraction_job_status"] in {"queued", "processing", "retry_wait"}
                    else ("extracted" if row["extraction_model"] else (row["extraction_job_status"] or ("queued" if row["download_state"] == "downloaded" else row["download_state"]))),
                "payable_total": str(total) if total is not None else None,
                "currency": currency.strip() if currency else None,
                "amount_missing": total is None,
            }
        )
    return result


def get_receipt_detail(media_id: int) -> dict[str, Any]:
    with engine.connect() as connection:
        row = _select_detail(connection, media_id)
        if row is None:
            raise ReviewError("receipt_not_found", 404)
        events = connection.execute(
            text(
                """SELECT id, reviewer_email, action, before_state, after_state, created_at
                   FROM receipt_review_events WHERE media_file_id = :id ORDER BY created_at DESC, id DESC"""
            ),
            {"id": media_id},
        ).mappings().all()
        duplicate_matches = connection.execute(
            text(
                """SELECT dup_match.id, dup_match.candidate_media_id, dup_match.matched_media_id,
                          dup_match.similarity_score, dup_match.match_reasons, dup_match.status,
                          source.message_id AS matched_message_id, source.sent_at AS matched_sent_at,
                          COALESCE(review.payable_total, extraction.payable_total) AS matched_total,
                          COALESCE(review.currency, extraction.currency) AS matched_currency,
                          project.name AS matched_project_name
                   FROM receipt_duplicate_matches dup_match
                   JOIN media_files matched ON matched.id = CASE
                       WHEN dup_match.candidate_media_id = :id THEN dup_match.matched_media_id
                       ELSE dup_match.candidate_media_id END
                   JOIN telegram_messages source ON source.id = matched.telegram_message_id
                   LEFT JOIN receipt_reviews review ON review.media_file_id = matched.id
                   LEFT JOIN projects project ON project.id = COALESCE(review.project_id, matched.project_id)
                   LEFT JOIN LATERAL (
                       SELECT candidate.payable_total, candidate.currency FROM receipt_extractions candidate
                       WHERE candidate.media_file_id = matched.id ORDER BY candidate.created_at DESC LIMIT 1
                   ) extraction ON true
                   WHERE dup_match.status = 'possible'
                     AND :id IN (dup_match.candidate_media_id, dup_match.matched_media_id)
                   ORDER BY dup_match.similarity_score DESC, dup_match.created_at DESC"""
            ),
            {"id": media_id},
        ).mappings().all()
        exact_duplicate = connection.execute(
            text("SELECT exact_duplicate_of_media_id FROM media_files WHERE id = :id"),
            {"id": media_id},
        ).scalar()
    detail = _detail_from_row(row)
    detail["review"]["status"] = (
        "duplicate" if exact_duplicate is not None else
        "possible_duplicate" if duplicate_matches else detail["review"]["status"]
    )
    return {
        **detail,
        "exact_duplicate_of_media_id": int(exact_duplicate) if exact_duplicate is not None else None,
        "possible_duplicate_matches": [
            {"match_id": int(match["id"]), "media_id": int(match["matched_media_id"] if int(match["candidate_media_id"]) == media_id else match["candidate_media_id"]),
             "message_id": int(match["matched_message_id"]), "sent_at": match["matched_sent_at"].isoformat(),
             "similarity_score": float(match["similarity_score"]), "reasons": match["match_reasons"],
             "project_name": match["matched_project_name"],
             "payable_total": str(match["matched_total"]) if match["matched_total"] is not None else None,
             "currency": match["matched_currency"].strip() if match["matched_currency"] else None}
            for match in duplicate_matches
        ],
        "history": [
            {"id": int(event["id"]), "reviewer_email": event["reviewer_email"], "action": event["action"],
             "before": event["before_state"], "after": event["after_state"],
             "created_at": event["created_at"].isoformat()}
            for event in events
        ],
    }


def request_receipt_reprocessing(media_id: int, reviewer_subject: str, reviewer_email: str) -> None:
    """Queue a fresh extraction without changing a human-reviewed receipt record."""
    with engine.begin() as connection:
        media = connection.execute(
            text("""SELECT download_state, exact_duplicate_of_media_id
                   FROM media_files WHERE id = :id FOR UPDATE"""),
            {"id": media_id},
        ).mappings().first()
        if not media:
            raise ReviewError("receipt_not_found", 404)
        if media["download_state"] != "downloaded":
            raise ReviewError("image_not_available", 409)
        if media["exact_duplicate_of_media_id"] is not None:
            raise ReviewError("duplicate_not_reprocessable", 409)

        extraction = connection.execute(
            text("SELECT 1 FROM receipt_extractions WHERE media_file_id = :id LIMIT 1"),
            {"id": media_id},
        ).first()
        if not extraction:
            raise ReviewError("extraction_not_found", 409)

        job = connection.execute(
            text("""SELECT id, status, attempt_count FROM processing_jobs
                   WHERE media_file_id = :id AND job_type = 'extract_receipt'
                   ORDER BY updated_at DESC, created_at DESC LIMIT 1 FOR UPDATE"""),
            {"id": media_id},
        ).mappings().first()
        if job and job["status"] in {"queued", "processing", "retry_wait"}:
            raise ReviewError("extraction_in_progress", 409)

        if job:
            connection.execute(
                text("""UPDATE processing_jobs SET status = 'queued', attempt_count = 0,
                          available_at = now(), lease_expires_at = NULL, lease_token = NULL,
                          last_error_code = NULL, updated_at = now() WHERE id = :id"""),
                {"id": job["id"]},
            )
            previous_status = job["status"]
        else:
            connection.execute(
                text("""INSERT INTO processing_jobs (media_file_id, job_type, schema_version, status)
                       VALUES (:id, 'extract_receipt', 'manual-reprocess', 'queued')"""),
                {"id": media_id},
            )
            previous_status = None

        connection.execute(
            text("""INSERT INTO receipt_review_events
                       (media_file_id, reviewer_subject, reviewer_email, action, before_state, after_state)
                   VALUES (:id, :subject, :email, 'reprocessing_requested',
                           CAST(:before AS JSONB), CAST(:after AS JSONB))"""),
            {"id": media_id, "subject": reviewer_subject, "email": reviewer_email,
             "before": json.dumps({"extraction_job_status": previous_status}),
             "after": json.dumps({"extraction_job_status": "queued"})},
        )


def get_private_image(media_id: int) -> tuple[Path, str]:
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT storage_key, mime_type, download_state FROM media_files WHERE id = :id"),
            {"id": media_id},
        ).mappings().first()
    if not row:
        raise ReviewError("receipt_not_found", 404)
    if row["download_state"] != "downloaded":
        raise ReviewError("image_not_available", 409)
    root = Path(settings.media_root).resolve()
    target = (root / row["storage_key"]).resolve()
    if root not in target.parents or not target.is_file():
        raise ReviewError("image_not_available", 404)
    mime_type = row["mime_type"] if row["mime_type"] in {"image/jpeg", "image/png", "image/webp", "image/gif"} else "application/octet-stream"
    return target, mime_type


def save_corrections(media_id: int, patch: dict[str, Any], reviewer_subject: str, reviewer_email: str) -> None:
    with engine.begin() as connection:
        _lock_media(connection, media_id)
        _ensure_review(connection, media_id)
        before = _state(connection, media_id)
        _apply_patch(connection, media_id, patch)
        if patch:
            connection.execute(
                text("""UPDATE receipt_reviews SET status = 'pending', confirmed_at = NULL,
                          confirmation_source = 'reviewer',
                          duplicate_of_media_id = NULL, updated_by_subject = :subject,
                          updated_by_email = :email, updated_at = now() WHERE media_file_id = :id"""),
                {"id": media_id, "subject": reviewer_subject, "email": reviewer_email},
            )
        after = _state(connection, media_id)
        if patch:
            _append_event(connection, media_id, reviewer_subject, reviewer_email, "correction_saved", before, after)


def confirm_receipt(media_id: int, patch: dict[str, Any], reviewer_subject: str, reviewer_email: str) -> None:
    with engine.begin() as connection:
        _lock_media(connection, media_id)
        _ensure_review(connection, media_id)
        before = _state(connection, media_id)
        _apply_patch(connection, media_id, patch)
        current = _state(connection, media_id)
        if current["payable_total"] is None or Decimal(str(current["payable_total"])) < 0:
            raise ReviewError("payable_total_required", 422)
        if not current["currency"] or current["currency"] not in KNOWN_CURRENCIES:
            raise ReviewError("valid_currency_required", 422)
        if current["project_id"] is None:
            raise ReviewError("project_required", 422)
        connection.execute(
            text("""UPDATE receipt_reviews SET status = 'confirmed', confirmed_at = now(),
                      confirmation_source = 'reviewer',
                      duplicate_of_media_id = NULL, updated_by_subject = :subject,
                      updated_by_email = :email, updated_at = now() WHERE media_file_id = :id"""),
            {"id": media_id, "subject": reviewer_subject, "email": reviewer_email},
        )
        after = _state(connection, media_id)
        _append_event(connection, media_id, reviewer_subject, reviewer_email, "confirmed", before, after)


def reject_receipt(media_id: int, reviewer_subject: str, reviewer_email: str) -> None:
    _transition(media_id, "rejected", "rejected", reviewer_subject, reviewer_email)


def mark_possible_duplicate(media_id: int, reviewer_subject: str, reviewer_email: str) -> None:
    _transition(media_id, "possible_duplicate", "marked_possible_duplicate", reviewer_subject, reviewer_email)


def resolve_duplicate(
    media_id: int,
    is_duplicate: bool,
    duplicate_of_media_id: int | None,
    reviewer_subject: str,
    reviewer_email: str,
) -> None:
    if is_duplicate and duplicate_of_media_id is None:
        raise ReviewError("duplicate_target_required", 422)
    if duplicate_of_media_id == media_id:
        raise ReviewError("invalid_duplicate_target", 422)
    with engine.begin() as connection:
        _lock_media(connection, media_id)
        if duplicate_of_media_id is not None and not connection.execute(
            text("SELECT 1 FROM media_files WHERE id = :id"), {"id": duplicate_of_media_id}
        ).first():
            raise ReviewError("duplicate_target_not_found", 404)
        _ensure_review(connection, media_id)
        before = _state(connection, media_id)
        if duplicate_of_media_id is not None:
            match_result = connection.execute(
                text("""UPDATE receipt_duplicate_matches SET status = :match_status,
                          resolved_by_subject = :subject, resolved_by_email = :email,
                          resolved_at = now(), updated_at = now()
                       WHERE status = 'possible' AND (
                         (candidate_media_id = :media_id AND matched_media_id = :target_id) OR
                         (candidate_media_id = :target_id AND matched_media_id = :media_id))
                       RETURNING id"""),
                {"match_status": "duplicate" if is_duplicate else "not_duplicate", "subject": reviewer_subject,
                 "email": reviewer_email, "media_id": media_id, "target_id": duplicate_of_media_id},
            ).mappings().all()
        else:
            match_result = connection.execute(
                text("""UPDATE receipt_duplicate_matches SET status = 'not_duplicate',
                          resolved_by_subject = :subject, resolved_by_email = :email,
                          resolved_at = now(), updated_at = now()
                       WHERE status = 'possible' AND :media_id IN (candidate_media_id, matched_media_id)
                       RETURNING id"""),
                {"subject": reviewer_subject, "email": reviewer_email, "media_id": media_id},
            ).mappings().all()
        connection.execute(
            text("""UPDATE receipt_reviews SET
                      status = CASE WHEN :is_duplicate THEN 'duplicate'
                                    WHEN status IN ('possible_duplicate', 'duplicate') THEN 'pending'
                                    ELSE status END,
                      duplicate_of_media_id = :duplicate_id,
                      confirmed_at = CASE WHEN :is_duplicate OR status IN ('possible_duplicate', 'duplicate')
                                          THEN NULL ELSE confirmed_at END,
                      confirmation_source = 'reviewer', updated_by_subject = :subject, updated_by_email = :email,
                      updated_at = now() WHERE media_file_id = :id"""),
            {"id": media_id, "is_duplicate": is_duplicate,
             "duplicate_id": duplicate_of_media_id if is_duplicate else None,
             "subject": reviewer_subject, "email": reviewer_email},
        )
        after = _state(connection, media_id)
        if match_result:
            after["resolved_match_ids"] = [int(item["id"]) for item in match_result]
            after["match_resolution"] = "duplicate" if is_duplicate else "not_duplicate"
        _append_event(connection, media_id, reviewer_subject, reviewer_email, "duplicate_resolved", before, after)


def _transition(media_id: int, status: str, action: str, subject: str, email: str) -> None:
    with engine.begin() as connection:
        _lock_media(connection, media_id)
        _ensure_review(connection, media_id)
        before = _state(connection, media_id)
        connection.execute(
            text("""UPDATE receipt_reviews SET status = :status, confirmed_at = NULL,
                      confirmation_source = 'reviewer',
                      duplicate_of_media_id = NULL, updated_by_subject = :subject,
                      updated_by_email = :email, updated_at = now() WHERE media_file_id = :id"""),
            {"id": media_id, "status": status, "subject": subject, "email": email},
        )
        after = _state(connection, media_id)
        _append_event(connection, media_id, subject, email, action, before, after)


def _lock_media(connection, media_id: int) -> None:
    if not connection.execute(text("SELECT id FROM media_files WHERE id = :id FOR UPDATE"), {"id": media_id}).first():
        raise ReviewError("receipt_not_found", 404)


def _ensure_review(connection, media_id: int) -> None:
    connection.execute(
        text(
            """INSERT INTO receipt_reviews
                   (media_file_id, document_type, receipt_date, payable_total, currency, payment_mark, project_id)
               SELECT media.id, extraction.document_type, extraction.receipt_date, extraction.payable_total,
                      extraction.currency, extraction.payment_mark, media.project_id
               FROM media_files media
               LEFT JOIN LATERAL (
                   SELECT candidate.* FROM receipt_extractions candidate
                   WHERE candidate.media_file_id = media.id ORDER BY candidate.created_at DESC LIMIT 1
               ) extraction ON true
               WHERE media.id = :id ON CONFLICT (media_file_id) DO NOTHING"""
        ),
        {"id": media_id},
    )


def _apply_patch(connection, media_id: int, patch: dict[str, Any]) -> None:
    allowed = {"payable_total", "currency", "receipt_date", "document_type", "payment_mark", "project_id"}
    if set(patch) - allowed:
        raise ReviewError("invalid_correction")
    if not patch:
        return
    values: dict[str, Any] = {"id": media_id}
    assignments = []
    if "payable_total" in patch:
        total = patch["payable_total"]
        if total is not None and (Decimal(total) < 0 or Decimal(total) > Decimal("99999999999999.9999")):
            raise ReviewError("invalid_payable_total", 422)
        values["payable_total"] = total
        assignments.append("payable_total = :payable_total")
    if "currency" in patch:
        currency = patch["currency"].strip().upper() if patch["currency"] else None
        if currency and currency not in KNOWN_CURRENCIES:
            raise ReviewError("invalid_currency", 422)
        values["currency"] = currency
        assignments.append("currency = :currency")
    if "receipt_date" in patch:
        values["receipt_date"] = patch["receipt_date"]
        assignments.append("receipt_date = :receipt_date")
    if "document_type" in patch:
        if patch["document_type"] is not None and patch["document_type"] not in DOCUMENT_TYPES:
            raise ReviewError("invalid_document_type", 422)
        values["document_type"] = patch["document_type"]
        assignments.append("document_type = :document_type")
    if "payment_mark" in patch:
        if patch["payment_mark"] is not None and patch["payment_mark"] not in PAYMENT_MARKS:
            raise ReviewError("invalid_payment_mark", 422)
        values["payment_mark"] = patch["payment_mark"]
        assignments.append("payment_mark = :payment_mark")
    if "project_id" in patch:
        project_id = patch["project_id"]
        if project_id is not None:
            project = connection.execute(
                text("SELECT is_archived FROM projects WHERE id = :id"), {"id": project_id}
            ).first()
            if not project:
                raise ReviewError("project_not_found", 404)
            if project[0]:
                raise ReviewError("project_archived", 409)
        values["project_id"] = project_id
        assignments.append("project_id = :project_id")
        connection.execute(
            text("""UPDATE media_files SET project_id = :project_id,
                      project_assignment_source = CASE WHEN :project_id IS NULL THEN NULL ELSE 'reviewer' END,
                      updated_at = now() WHERE id = :id"""),
            {"id": media_id, "project_id": project_id},
        )
    connection.execute(
        text("UPDATE receipt_reviews SET " + ", ".join(assignments) + ", updated_at = now() WHERE media_file_id = :id"),
        values,
    )


def _state(connection, media_id: int) -> dict[str, Any]:
    row = connection.execute(
        text("""SELECT status, document_type, receipt_date, payable_total, currency, payment_mark,
                          project_id, duplicate_of_media_id, confirmation_source
                   FROM receipt_reviews WHERE media_file_id = :id"""),
        {"id": media_id},
    ).mappings().one()
    return {
        "status": row["status"], "document_type": row["document_type"],
        "receipt_date": row["receipt_date"].isoformat() if row["receipt_date"] else None,
        "payable_total": str(row["payable_total"]) if row["payable_total"] is not None else None,
        "currency": row["currency"].strip() if row["currency"] else None,
        "payment_mark": row["payment_mark"], "project_id": row["project_id"],
        "duplicate_of_media_id": row["duplicate_of_media_id"],
        "confirmation_source": row["confirmation_source"],
    }


def _append_event(connection, media_id: int, subject: str, email: str, action: str,
                  before: dict[str, Any], after: dict[str, Any]) -> None:
    connection.execute(
        text("""INSERT INTO receipt_review_events
                   (media_file_id, reviewer_subject, reviewer_email, action, before_state, after_state)
               VALUES (:media_id, :subject, :email, :action, CAST(:before AS JSONB), CAST(:after AS JSONB))"""),
        {"media_id": media_id, "subject": subject, "email": email, "action": action,
         "before": json.dumps(before, ensure_ascii=False), "after": json.dumps(after, ensure_ascii=False)},
    )


def _select_detail(connection, media_id: int):
    return connection.execute(
        text(
            """SELECT media.id AS media_id, media.storage_key, media.mime_type, media.size_bytes,
                      media.sha256, media.download_state, media.project_id AS assigned_project_id,
                      media.exact_duplicate_of_media_id,
                      message.message_id, message.sent_at, message.sender_id,
                      message.text AS source_text, message.chat_id,
                      album.telegram_grouped_id, album.label_candidate, album.label_source,
                      album.association_status, album.label_evidence,
                      telegram_config.selected_chat_title,
                      extraction.document_type AS extracted_document_type,
                      extraction.receipt_date AS extracted_receipt_date,
                      extraction.payable_total AS extracted_total, extraction.currency AS extracted_currency,
                      extraction.amount_candidate, extraction.amount_role, extraction.amount_confidence,
                      extraction.printed_project_label, extraction.payment_mark AS extracted_payment_mark,
                      extraction.evidence_text, extraction.uncertainty_reason,
                      extraction.receipt_breakdown,
                      extraction.model, extraction.prompt_version, extraction.provider_response_id,
                      review.status, review.document_type, review.receipt_date,
                      review.payable_total, review.currency, review.payment_mark,
                      review.project_id, project.name AS project_name, review.duplicate_of_media_id,
                      review.confirmation_source,
                      job.status AS job_status, job.attempt_count, job.last_error_code
               FROM media_files media JOIN telegram_messages message ON message.id = media.telegram_message_id
               LEFT JOIN telegram_albums album ON album.id = message.album_id
               LEFT JOIN telegram_connection telegram_config ON telegram_config.id = 1
               LEFT JOIN LATERAL (
                   SELECT candidate.* FROM receipt_extractions candidate
                   WHERE candidate.media_file_id = media.id ORDER BY candidate.created_at DESC LIMIT 1
               ) extraction ON true
               LEFT JOIN receipt_reviews review ON review.media_file_id = media.id
               LEFT JOIN projects project ON project.id = COALESCE(review.project_id, media.project_id)
               LEFT JOIN processing_jobs job ON job.media_file_id = media.id AND job.job_type = 'extract_receipt'
               WHERE media.id = :id"""
        ),
        {"id": media_id},
    ).mappings().first()


def _detail_from_row(row) -> dict[str, Any]:
    review_exists = row["status"] is not None
    # Match status is attached by get_receipt_detail after loading the canonical review fields.
    effective_status = row["status"] or "pending"
    return {
        "media_id": int(row["media_id"]), "image_url": f"/api/v1/receipts/{row['media_id']}/image",
        "mime_type": row["mime_type"], "size_bytes": row["size_bytes"],
        "image_sha256": row["sha256"], "download_state": row["download_state"],
        "message_id": int(row["message_id"]), "sent_at": row["sent_at"].isoformat(),
        "sender_id": row["sender_id"], "source_text": row["source_text"], "chat_id": row["chat_id"],
        "chat_title": row["selected_chat_title"], "grouped_id": row["telegram_grouped_id"],
        "chat_label": row["label_candidate"], "label_source": row["label_source"],
        "association_status": row["association_status"], "label_evidence": row["label_evidence"] or [],
        "extraction_status": row["job_status"] if row["job_status"] in {"queued", "processing", "retry_wait"}
            else ("extracted" if row["model"] else (row["job_status"] or row["download_state"])),
        "attempt_count": row["attempt_count"] or 0, "last_error_code": row["last_error_code"],
        "extraction": {
            "document_type": row["extracted_document_type"],
            "receipt_date": row["extracted_receipt_date"].isoformat() if row["extracted_receipt_date"] else None,
            "payable_total": str(row["extracted_total"]) if row["extracted_total"] is not None else None,
            "currency": row["extracted_currency"].strip() if row["extracted_currency"] else None,
            "amount_candidate": row["amount_candidate"], "amount_role": row["amount_role"],
            "amount_confidence": row["amount_confidence"], "printed_project_label": row["printed_project_label"],
            "payment_mark": row["extracted_payment_mark"], "evidence_text": row["evidence_text"],
            "receipt_breakdown": row["receipt_breakdown"] or [],
            "uncertainty_reason": row["uncertainty_reason"], "model": row["model"],
            "prompt_version": row["prompt_version"], "provider_response_id": row["provider_response_id"],
        },
        "review": {
            "status": effective_status,
            "document_type": row["document_type"] if review_exists else row["extracted_document_type"],
            "receipt_date": (row["receipt_date"] if review_exists else row["extracted_receipt_date"]).isoformat()
                if (row["receipt_date"] if review_exists else row["extracted_receipt_date"]) else None,
            "payable_total": str(row["payable_total"] if review_exists else row["extracted_total"])
                if (row["payable_total"] if review_exists else row["extracted_total"]) is not None else None,
            "currency": (row["currency"] if review_exists else row["extracted_currency"]).strip()
                if (row["currency"] if review_exists else row["extracted_currency"]) else None,
            "payment_mark": row["payment_mark"] if review_exists else row["extracted_payment_mark"],
            "project_id": row["project_id"] if review_exists else row["assigned_project_id"],
            "project_name": row["project_name"], "duplicate_of_media_id": row["duplicate_of_media_id"],
            "confirmation_source": row["confirmation_source"],
        },
    }
