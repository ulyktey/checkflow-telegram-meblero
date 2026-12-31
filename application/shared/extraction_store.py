"""Persistence boundary for versioned receipt extraction candidates."""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import text

from shared.audit import engine
from shared.job_queue import JobLeaseLost


def get_claimed_media(job_id: UUID, lease_token: UUID) -> dict[str, Any]:
    with engine.connect() as connection:
        row = connection.execute(
            text(
                """SELECT job.media_file_id, job.schema_version, media.storage_key, media.mime_type,
                          media.sha256, media.size_bytes, media.download_state
                   FROM processing_jobs job JOIN media_files media ON media.id = job.media_file_id
                   WHERE job.id = :job_id AND job.status = 'processing' AND job.lease_token = :lease_token"""
            ),
            {"job_id": str(job_id), "lease_token": str(lease_token)},
        ).mappings().first()
    if not row:
        raise JobLeaseLost("Processing job lease was lost")
    if row["download_state"] != "downloaded" or not row["storage_key"]:
        raise ValueError("source_media_not_ready")
    return dict(row)


def save_extraction(
    job_id: UUID,
    lease_token: UUID,
    schema_version: str,
    image_sha256: str,
    model: str,
    prompt_version: str,
    response_id: str | None,
    result: dict[str, Any],
) -> None:
    with engine.begin() as connection:
        job = connection.execute(
            text(
                """SELECT media_file_id FROM processing_jobs
                   WHERE id = :job_id AND status = 'processing' AND lease_token = :lease_token FOR UPDATE"""
            ),
            {"job_id": str(job_id), "lease_token": str(lease_token)},
        ).mappings().first()
        if not job:
            raise JobLeaseLost("Processing job lease was lost")
        connection.execute(
            text(
                """INSERT INTO receipt_extractions
                   (media_file_id, schema_version, image_sha256, model, prompt_version, provider_response_id,
                    document_type, receipt_date, amount_candidate, amount_role, amount_confidence,
                    payable_total, currency, printed_project_label, payment_mark, evidence_text,
                    uncertainty_reason, validation_warnings, receipt_breakdown, raw_output)
                   VALUES (:media_file_id, :schema_version, :image_sha256, :model, :prompt_version, :response_id,
                    :document_type, :receipt_date, :amount_candidate, :amount_role, :amount_confidence,
                    :payable_total, :currency, :printed_project_label, :payment_mark, :evidence_text,
                    :uncertainty_reason, CAST(:warnings AS JSONB), CAST(:receipt_breakdown AS JSONB), CAST(:raw_output AS JSONB))
                   ON CONFLICT (media_file_id, schema_version) DO UPDATE SET
                    image_sha256 = EXCLUDED.image_sha256, model = EXCLUDED.model, prompt_version = EXCLUDED.prompt_version,
                    provider_response_id = EXCLUDED.provider_response_id,
                    document_type = EXCLUDED.document_type, receipt_date = EXCLUDED.receipt_date,
                    amount_candidate = EXCLUDED.amount_candidate, amount_role = EXCLUDED.amount_role,
                    amount_confidence = EXCLUDED.amount_confidence, payable_total = EXCLUDED.payable_total,
                    currency = EXCLUDED.currency, printed_project_label = EXCLUDED.printed_project_label,
                    payment_mark = EXCLUDED.payment_mark, evidence_text = EXCLUDED.evidence_text,
                    uncertainty_reason = EXCLUDED.uncertainty_reason,
                    validation_warnings = EXCLUDED.validation_warnings, receipt_breakdown = EXCLUDED.receipt_breakdown,
                    raw_output = EXCLUDED.raw_output,
                    updated_at = now()"""
            ),
            {
                "media_file_id": job["media_file_id"], "schema_version": schema_version,
                "image_sha256": image_sha256,
                "model": model, "prompt_version": prompt_version, "response_id": response_id,
                **{key: result[key] for key in (
                    "document_type", "receipt_date", "amount_candidate", "amount_role",
                    "amount_confidence", "payable_total", "currency", "printed_project_label",
                    "payment_mark", "evidence_text", "uncertainty_reason",
                )},
                "warnings": json.dumps(result["validation_warnings"], ensure_ascii=False),
                "receipt_breakdown": json.dumps(result["receipt_breakdown"], ensure_ascii=False, default=str),
                "raw_output": json.dumps(result["raw_output"], ensure_ascii=False),
            },
        )
        _resolve_number_mismatches(connection, int(job["media_file_id"]))
        _record_possible_duplicates(connection, int(job["media_file_id"]), schema_version)
        _auto_confirm_if_ready(connection, int(job["media_file_id"]), schema_version)
        updated = connection.execute(
            text(
                """UPDATE processing_jobs SET status = 'completed', lease_expires_at = NULL,
                       lease_token = NULL, last_error_code = NULL, updated_at = now()
                   WHERE id = :job_id AND status = 'processing' AND lease_token = :lease_token"""
            ),
            {"job_id": str(job_id), "lease_token": str(lease_token)},
        )
        if updated.rowcount != 1:
            raise JobLeaseLost("Processing job lease was lost")


def _auto_confirm_if_ready(connection, media_file_id: int, schema_version: str) -> None:
    row = connection.execute(
        text(
            """SELECT extraction.document_type, extraction.receipt_date, extraction.payable_total,
                      extraction.currency, extraction.payment_mark, media.project_id
               FROM receipt_extractions extraction
               JOIN media_files media ON media.id = extraction.media_file_id
               WHERE extraction.media_file_id = :media_id AND extraction.schema_version = :schema_version
                 AND extraction.payable_total IS NOT NULL AND extraction.currency IS NOT NULL
                 AND media.project_id IS NOT NULL
                 AND media.exact_duplicate_of_media_id IS NULL
                 AND NOT EXISTS (SELECT 1 FROM receipt_duplicate_matches match
                                 WHERE match.status = 'possible'
                                   AND :media_id IN (match.candidate_media_id, match.matched_media_id))"""
        ),
        {"media_id": media_file_id, "schema_version": schema_version},
    ).mappings().first()
    if not row:
        return
    inserted = connection.execute(
        text(
            """INSERT INTO receipt_reviews
                   (media_file_id, status, document_type, receipt_date, payable_total,
                    currency, payment_mark, project_id, confirmed_at, updated_by_subject,
                    updated_by_email, confirmation_source)
               VALUES (:media_id, 'confirmed', :document_type, :receipt_date, :payable_total,
                       :currency, :payment_mark, :project_id, now(), 'system:extraction',
                       'automatic@receipt-inbox.local', 'automatic_extraction')
               ON CONFLICT (media_file_id) DO NOTHING
               RETURNING media_file_id"""
        ),
        {"media_id": media_file_id, **dict(row)},
    ).first()
    if not inserted:
        return
    before = json.dumps({"status": "pending"})
    after = json.dumps({
        "status": "confirmed", "document_type": row["document_type"],
        "receipt_date": row["receipt_date"].isoformat() if row["receipt_date"] else None,
        "payable_total": str(row["payable_total"]), "currency": row["currency"],
        "payment_mark": row["payment_mark"], "project_id": int(row["project_id"]),
        "confirmation_source": "automatic_extraction",
    })
    connection.execute(
        text("""INSERT INTO receipt_review_events
                   (media_file_id, reviewer_subject, reviewer_email, action, before_state, after_state)
               VALUES (:media_id, 'system:extraction', 'automatic@receipt-inbox.local',
                       'auto_confirmed', CAST(:before AS JSONB), CAST(:after AS JSONB))"""),
        {"media_id": media_file_id, "before": before, "after": after},
    )


def _record_possible_duplicates(connection, media_file_id: int, schema_version: str) -> None:
    """Record conservative receipt matches without changing or hiding either receipt."""
    connection.execute(
        text(
            """INSERT INTO receipt_duplicate_matches
                   (candidate_media_id, matched_media_id, similarity_score, match_reasons, rule_version)
               SELECT :candidate_id, other_media.id, 0.850,
                      jsonb_build_array('same_payable_total', 'same_currency', 'same_receipt_date',
                        CASE WHEN current_extraction.document_type = other_extraction.document_type
                                  AND current_extraction.document_type NOT IN ('unknown', 'other')
                             THEN 'same_document_type' ELSE 'document_type_not_specific' END),
                      'v1'
               FROM receipt_extractions current_extraction
               JOIN media_files current_media ON current_media.id = current_extraction.media_file_id
               JOIN receipt_extractions other_extraction
                 ON other_extraction.payable_total = current_extraction.payable_total
                AND upper(btrim(other_extraction.currency)) = upper(btrim(current_extraction.currency))
                AND other_extraction.receipt_date = current_extraction.receipt_date
                 AND NOT COALESCE((
                    COALESCE(current_extraction.receipt_breakdown->0->'document_identity'->>'kind', '') <> ''
                    AND current_extraction.receipt_breakdown->0->'document_identity'->>'kind' = other_extraction.receipt_breakdown->0->'document_identity'->>'kind'
                    AND COALESCE(current_extraction.receipt_breakdown->0->'document_identity'->>'number', '') <> ''
                    AND COALESCE(other_extraction.receipt_breakdown->0->'document_identity'->>'number', '') <> ''
                    AND current_extraction.receipt_breakdown->0->'document_identity'->>'number' <> other_extraction.receipt_breakdown->0->'document_identity'->>'number'
                ), false)
               JOIN media_files other_media ON other_media.id = other_extraction.media_file_id
               WHERE current_extraction.media_file_id = :candidate_id
                 AND current_extraction.schema_version = :schema_version
                 AND current_extraction.payable_total IS NOT NULL
                 AND current_extraction.currency IS NOT NULL
                 AND current_extraction.receipt_date IS NOT NULL
                 AND other_media.id <> current_media.id
                 AND (current_media.sha256 IS NULL OR other_media.sha256 IS NULL
                      OR current_media.sha256 <> other_media.sha256)
                 AND (current_extraction.document_type IS NULL OR other_extraction.document_type IS NULL
                      OR current_extraction.document_type IN ('unknown', 'other')
                      OR other_extraction.document_type IN ('unknown', 'other')
                      OR current_extraction.document_type = other_extraction.document_type)
                 AND NOT EXISTS (
                     SELECT 1 FROM receipt_duplicate_matches resolved
                     WHERE resolved.candidate_media_id = :candidate_id
                       AND resolved.matched_media_id = other_media.id
                       AND resolved.status = 'not_duplicate'
                 )
               ON CONFLICT (candidate_media_id, matched_media_id, rule_version) DO NOTHING"""
        ),
        {"candidate_id": media_file_id, "schema_version": schema_version},
    )


def _resolve_number_mismatches(connection, media_file_id: int) -> set[int]:
    """Clear only unresolved automatic matches after both numbers become available."""
    rows = connection.execute(text("""UPDATE receipt_duplicate_matches match
        SET status = 'not_duplicate', resolved_by_subject = 'system:document-number',
            resolved_by_email = 'automatic@receipt-inbox.local', resolved_at = now(), updated_at = now()
        FROM receipt_extractions left_extraction, receipt_extractions right_extraction
        WHERE match.status = 'possible'
          AND :media_id IN (match.candidate_media_id, match.matched_media_id)
          AND left_extraction.media_file_id = match.candidate_media_id
          AND right_extraction.media_file_id = match.matched_media_id
          AND left_extraction.schema_version = :schema_version
          AND right_extraction.schema_version = :schema_version
          AND COALESCE(left_extraction.receipt_breakdown->0->'document_identity'->>'kind', '') <> ''
          AND left_extraction.receipt_breakdown->0->'document_identity'->>'kind' = right_extraction.receipt_breakdown->0->'document_identity'->>'kind'
          AND COALESCE(left_extraction.receipt_breakdown->0->'document_identity'->>'number', '') <> ''
          AND COALESCE(right_extraction.receipt_breakdown->0->'document_identity'->>'number', '') <> ''
          AND left_extraction.receipt_breakdown->0->'document_identity'->>'number' <> right_extraction.receipt_breakdown->0->'document_identity'->>'number'
        RETURNING match.candidate_media_id, match.matched_media_id"""),
        {"media_id": media_file_id, "schema_version": "receipt-v2"}).all()
    return {int(value) for row in rows for value in row}


def list_extractions(limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """SELECT media.id AS media_id, media.mime_type, media.size_bytes, media.download_state,
                          message.message_id, message.sent_at, album.label_candidate, album.association_status,
                          job.status AS job_status, job.attempt_count, job.last_error_code,
                          extraction.document_type, extraction.receipt_date, extraction.amount_candidate,
                          extraction.amount_role, extraction.amount_confidence, extraction.payable_total,
                          extraction.currency, extraction.printed_project_label, extraction.payment_mark,
                          extraction.evidence_text, extraction.uncertainty_reason, extraction.receipt_breakdown,
                          extraction.model, extraction.prompt_version, extraction.review_status
                   FROM media_files media
                   JOIN telegram_messages message ON message.id = media.telegram_message_id
                   LEFT JOIN telegram_albums album ON album.id = message.album_id
                   LEFT JOIN processing_jobs job ON job.media_file_id = media.id AND job.job_type = 'extract_receipt'
                   LEFT JOIN LATERAL (
                       SELECT candidate.* FROM receipt_extractions candidate
                       WHERE candidate.media_file_id = media.id ORDER BY candidate.created_at DESC LIMIT 1
                   ) extraction ON true
                   ORDER BY message.sent_at DESC, media.id DESC LIMIT :limit OFFSET :offset"""
            ),
            {"limit": max(1, min(limit, 501)), "offset": max(0, offset)},
        ).mappings().all()
    return [
        {
            "media_id": int(row["media_id"]), "mime_type": row["mime_type"],
            "size_bytes": row["size_bytes"], "download_state": row["download_state"],
            "message_id": int(row["message_id"]), "sent_at": row["sent_at"].isoformat(),
            "chat_label": row["label_candidate"], "association_status": row["association_status"],
            "extraction_status": "extracted" if row["review_status"] else (row["job_status"] or ("queued" if row["download_state"] == "downloaded" else row["download_state"])),
            "attempt_count": row["attempt_count"] or 0, "last_error_code": row["last_error_code"],
            "document_type": row["document_type"],
            "receipt_date": row["receipt_date"].isoformat() if row["receipt_date"] else None,
            "amount_candidate": row["amount_candidate"], "amount_role": row["amount_role"],
            "amount_confidence": row["amount_confidence"],
            "payable_total": str(row["payable_total"]) if row["payable_total"] is not None else None,
            "currency": row["currency"].strip() if row["currency"] else None,
            "printed_project_label": row["printed_project_label"],
            "payment_mark": row["payment_mark"], "evidence_text": row["evidence_text"],
            "receipt_breakdown": row["receipt_breakdown"] or [],
            "uncertainty_reason": row["uncertainty_reason"], "model": row["model"],
            "prompt_version": row["prompt_version"], "review_status": row["review_status"],
        }
        for row in rows
    ]
