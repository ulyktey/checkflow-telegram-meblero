"""Versioned, path-free JSON export built from canonical receipt review data."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import text

from shared.audit import engine

EXPORT_STATUSES = {
    "all", "pending", "confirmed", "rejected", "possible_duplicate", "duplicate",
    "confirmed_paid", "payment_unverified", "needs_review",
}

_EXPORT_STATE = """WITH receipt_export AS (
    SELECT media.id AS media_id, message.message_id, message.chat_id, message.sent_at,
           message.text AS source_text,
           COALESCE(review.project_id, media.project_id) AS project_id,
           project.name AS project_name,
           CASE WHEN review.media_file_id IS NOT NULL THEN review.document_type ELSE extraction.document_type END AS document_type,
           CASE WHEN review.media_file_id IS NOT NULL THEN review.receipt_date ELSE extraction.receipt_date END AS receipt_date,
           CASE WHEN review.media_file_id IS NOT NULL THEN review.payable_total ELSE extraction.payable_total END AS payable_total,
           CASE WHEN review.media_file_id IS NOT NULL THEN review.currency ELSE extraction.currency END AS currency,
           CASE WHEN review.media_file_id IS NOT NULL THEN review.payment_mark ELSE extraction.payment_mark END AS payment_mark,
           COALESCE(review.status, 'pending') AS review_status,
           review.confirmed_at,
           review.duplicate_of_media_id,
           media.exact_duplicate_of_media_id,
           extraction.model AS extraction_model,
           extraction.prompt_version,
           COALESCE(review.receipt_date, extraction.receipt_date, (message.sent_at AT TIME ZONE 'UTC')::date) AS effective_date,
           CASE
             WHEN media.exact_duplicate_of_media_id IS NOT NULL OR review.status = 'duplicate' THEN 'duplicate'
             WHEN EXISTS (SELECT 1 FROM receipt_duplicate_matches dup_match
                          WHERE dup_match.status = 'possible'
                            AND media.id IN (dup_match.candidate_media_id, dup_match.matched_media_id)) THEN 'possible_duplicate'
             ELSE COALESCE(review.status, 'pending')
           END AS effective_status,
           CASE
             WHEN media.exact_duplicate_of_media_id IS NOT NULL OR review.status = 'duplicate' THEN 'duplicate'
             WHEN EXISTS (SELECT 1 FROM receipt_duplicate_matches dup_match
                          WHERE dup_match.status = 'possible'
                            AND media.id IN (dup_match.candidate_media_id, dup_match.matched_media_id)) THEN 'possible_duplicate'
             WHEN review.status = 'confirmed' AND review.payable_total IS NOT NULL
                  AND review.payable_total >= 0 AND review.currency IS NOT NULL
                  AND char_length(btrim(review.currency)) = 3
               THEN CASE WHEN review.payment_mark = 'paid' THEN 'confirmed_paid' ELSE 'payment_unverified' END
             WHEN review.status = 'confirmed' THEN 'needs_review'
             WHEN review.status = 'rejected' THEN 'rejected'
             WHEN review.status = 'possible_duplicate' THEN 'possible_duplicate'
             ELSE 'needs_review'
           END AS summary_category
    FROM media_files media
    JOIN telegram_messages message ON message.id = media.telegram_message_id
    LEFT JOIN receipt_reviews review ON review.media_file_id = media.id
    LEFT JOIN projects project ON project.id = COALESCE(review.project_id, media.project_id)
    LEFT JOIN LATERAL (
        SELECT candidate.* FROM receipt_extractions candidate
        WHERE candidate.media_file_id = media.id ORDER BY candidate.created_at DESC LIMIT 1
    ) extraction ON true
)"""


def export_receipts(
    project_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    status: str = "all",
    limit: int = 500,
    offset: int = 0,
) -> dict[str, Any]:
    if status not in EXPORT_STATUSES:
        raise ValueError("invalid_export_status")
    if date_from and date_to and date_from > date_to:
        raise ValueError("invalid_date_range")
    filters = """WHERE (:project_id IS NULL OR project_id = :project_id)
                   AND (:date_from IS NULL OR effective_date >= :date_from)
                   AND (:date_to IS NULL OR effective_date <= :date_to)
                   AND (:status = 'all' OR effective_status = :status OR summary_category = :status)"""
    params = {
        "project_id": project_id, "date_from": date_from, "date_to": date_to,
        "status": status, "limit": max(1, min(limit, 1000)), "offset": max(0, offset),
    }
    filter_params = {key: params[key] for key in ("project_id", "date_from", "date_to", "status")}
    with engine.connect() as connection:
        count = connection.execute(
            text(_EXPORT_STATE + " SELECT count(*) FROM receipt_export " + filters), filter_params
        ).scalar_one()
        rows = connection.execute(
            text(
                _EXPORT_STATE + " SELECT * FROM receipt_export " + filters
                + " ORDER BY sent_at DESC, media_id DESC LIMIT :limit OFFSET :offset"
            ),
            params,
        ).mappings().all()
    receipts = [
        {
            "media_id": int(row["media_id"]),
            "source": {
                "chat_id": row["chat_id"],
                "message_id": int(row["message_id"]),
                "sent_at": row["sent_at"].isoformat(),
                "text": row["source_text"],
            },
            "project": {"id": int(row["project_id"]) if row["project_id"] is not None else None,
                        "name": row["project_name"]},
            "receipt": {
                "document_type": row["document_type"],
                "receipt_date": row["receipt_date"].isoformat() if row["receipt_date"] else None,
                "payable_total": str(row["payable_total"]) if row["payable_total"] is not None else None,
                "currency": row["currency"].strip() if row["currency"] else None,
                "payment_mark": row["payment_mark"],
            },
            "review": {
                "status": row["effective_status"],
                "summary_category": row["summary_category"],
                "stored_status": row["review_status"],
                "confirmed_at": row["confirmed_at"].isoformat() if row["confirmed_at"] else None,
                "duplicate_of_media_id": int(row["duplicate_of_media_id"]) if row["duplicate_of_media_id"] is not None else None,
                "exact_duplicate_of_media_id": int(row["exact_duplicate_of_media_id"]) if row["exact_duplicate_of_media_id"] is not None else None,
            },
            "extraction": {"model": row["extraction_model"], "prompt_version": row["prompt_version"]},
        }
        for row in rows
    ]
    page_limit = params["limit"]
    has_more = params["offset"] + len(receipts) < int(count)
    return {
        "schema_version": "1",
        "export_schema_version": "1",
        "filters": {"project_id": project_id, "date_from": date_from.isoformat() if date_from else None,
                    "date_to": date_to.isoformat() if date_to else None, "status": status},
        "pagination": {"limit": page_limit, "offset": params["offset"], "total": int(count),
                       "has_more": has_more,
                       "next_offset": params["offset"] + len(receipts) if has_more else None},
        "receipts": receipts,
    }
