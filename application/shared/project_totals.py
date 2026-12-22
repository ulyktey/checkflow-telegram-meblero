"""Explainable project summaries derived directly from canonical receipt review state."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text

from shared.audit import engine
from shared.project_store import ProjectStoreError

STATUS_CATEGORIES = {
    "confirmed_paid", "payment_unverified", "needs_review", "possible_duplicate", "duplicate", "rejected"
}

_RECEIPT_STATE = """WITH receipt_state AS (
    SELECT COALESCE(review.project_id, media.project_id) AS project_id,
           media.id AS media_id,
           COALESCE(review.status, 'pending') AS review_status,
           CASE
             WHEN media.exact_duplicate_of_media_id IS NOT NULL OR review.status = 'duplicate'
               THEN 'duplicate'
             WHEN EXISTS (SELECT 1 FROM receipt_duplicate_matches dup_match
                          WHERE dup_match.status = 'possible'
                            AND media.id IN (dup_match.candidate_media_id, dup_match.matched_media_id))
               THEN 'possible_duplicate'
             WHEN review.status = 'confirmed' AND review.payable_total IS NOT NULL
                  AND review.payable_total >= 0 AND review.currency IS NOT NULL
                  AND char_length(btrim(review.currency)) = 3
               THEN CASE WHEN review.payment_mark = 'paid' THEN 'confirmed_paid' ELSE 'payment_unverified' END
             WHEN review.status = 'confirmed' THEN 'needs_review'
             WHEN review.status IN ('possible_duplicate', 'duplicate') THEN review.status
             WHEN review.status = 'rejected' THEN 'rejected'
             ELSE 'needs_review'
           END AS category,
           CASE WHEN review.status = 'confirmed' AND review.payable_total >= 0
                     AND review.currency IS NOT NULL AND char_length(btrim(review.currency)) = 3
                THEN review.payable_total ELSE NULL END AS payable_total,
           CASE WHEN review.status = 'confirmed' AND review.payable_total >= 0
                     AND review.currency IS NOT NULL AND char_length(btrim(review.currency)) = 3
                THEN upper(btrim(review.currency)) ELSE NULL END AS currency,
           CASE WHEN extraction.model IS NOT NULL
                     AND COALESCE(review.payable_total, extraction.payable_total) IS NULL
                     AND COALESCE(review.status, 'pending') = 'pending'
                     AND media.exact_duplicate_of_media_id IS NULL
                     AND NOT EXISTS (SELECT 1 FROM receipt_duplicate_matches dup_match
                                     WHERE dup_match.status = 'possible'
                                       AND media.id IN (dup_match.candidate_media_id, dup_match.matched_media_id))
                THEN TRUE ELSE FALSE END AS amount_check_required,
           CASE WHEN review.media_file_id IS NOT NULL
                THEN COALESCE(review.receipt_date, (message.sent_at AT TIME ZONE 'UTC')::date)
                ELSE COALESCE(extraction.receipt_date, (message.sent_at AT TIME ZONE 'UTC')::date)
           END AS effective_date
    FROM media_files media
    LEFT JOIN receipt_reviews review ON review.media_file_id = media.id
    LEFT JOIN telegram_messages message ON message.id = media.telegram_message_id
    LEFT JOIN LATERAL (
        SELECT candidate.receipt_date, candidate.payable_total, candidate.model FROM receipt_extractions candidate
        WHERE candidate.media_file_id = media.id ORDER BY candidate.created_at DESC LIMIT 1
    ) extraction ON true
    WHERE COALESCE(review.project_id, media.project_id) IS NOT NULL
      AND (CAST(:date_from AS DATE) IS NULL OR CASE WHEN review.media_file_id IS NOT NULL
           THEN COALESCE(review.receipt_date, (message.sent_at AT TIME ZONE 'UTC')::date)
           ELSE COALESCE(extraction.receipt_date, (message.sent_at AT TIME ZONE 'UTC')::date) END >= CAST(:date_from AS DATE))
      AND (CAST(:date_to AS DATE) IS NULL OR CASE WHEN review.media_file_id IS NOT NULL
           THEN COALESCE(review.receipt_date, (message.sent_at AT TIME ZONE 'UTC')::date)
           ELSE COALESCE(extraction.receipt_date, (message.sent_at AT TIME ZONE 'UTC')::date) END <= CAST(:date_to AS DATE))
    UNION ALL
    SELECT receipt.project_id, -receipt.id AS media_id,
           receipt.status AS review_status,
           CASE WHEN receipt.status = 'rejected' THEN 'rejected'
                WHEN receipt.status = 'confirmed' AND receipt.payment_mark = 'paid' THEN 'confirmed_paid'
                WHEN receipt.status = 'confirmed' THEN 'payment_unverified'
                ELSE 'needs_review' END AS category,
           CASE WHEN receipt.status = 'confirmed' THEN receipt.payable_total ELSE NULL END AS payable_total,
           CASE WHEN receipt.status = 'confirmed' THEN upper(btrim(receipt.currency)) ELSE NULL END AS currency,
           FALSE AS amount_check_required,
           COALESCE(receipt.receipt_date, (message.sent_at AT TIME ZONE 'UTC')::date) AS effective_date
    FROM text_receipts receipt
    JOIN telegram_messages message ON message.id = receipt.telegram_message_row_id
    WHERE (CAST(:date_from AS DATE) IS NULL OR
           COALESCE(receipt.receipt_date, (message.sent_at AT TIME ZONE 'UTC')::date) >= CAST(:date_from AS DATE))
      AND (CAST(:date_to AS DATE) IS NULL OR
           COALESCE(receipt.receipt_date, (message.sent_at AT TIME ZONE 'UTC')::date) <= CAST(:date_to AS DATE))
)"""


def list_project_summaries(
    date_from: date | None = None,
    date_to: date | None = None,
    status: str = "all",
    include_archived: bool = False,
) -> list[dict[str, Any]]:
    _validate_filters(date_from, date_to, status)
    params = {"date_from": date_from, "date_to": date_to, "include_archived": include_archived}
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                _RECEIPT_STATE
                + """ SELECT project.id, project.name, project.created_at,
                          count(state.media_id) FILTER (WHERE state.category = 'confirmed_paid') AS confirmed_paid_count,
                          count(state.media_id) FILTER (WHERE state.category = 'payment_unverified') AS payment_unverified_count,
                          count(state.media_id) FILTER (WHERE state.category = 'needs_review') AS needs_review_count,
                          count(state.media_id) FILTER (WHERE state.amount_check_required) AS amount_check_count,
                          count(state.media_id) FILTER (WHERE state.category = 'possible_duplicate') AS possible_duplicate_count,
                          count(state.media_id) FILTER (WHERE state.category = 'duplicate') AS duplicate_count,
                          count(state.media_id) FILTER (WHERE state.category = 'rejected') AS rejected_count
                   FROM projects project LEFT JOIN receipt_state state ON state.project_id = project.id
                   WHERE (project.is_archived = FALSE OR :include_archived)
                   GROUP BY project.id ORDER BY project.created_at DESC, project.id DESC"""
            ),
            params,
        ).mappings().all()
        totals = connection.execute(
            text(
                _RECEIPT_STATE
                + """ SELECT state.project_id, state.category, state.currency, SUM(state.payable_total) AS total
                   FROM receipt_state state
                   WHERE state.category IN ('confirmed_paid', 'payment_unverified')
                   GROUP BY state.project_id, state.category, state.currency
                   ORDER BY state.project_id, state.currency, state.category"""
            ),
            params,
        ).mappings().all()
        client_totals = connection.execute(
            text("""SELECT payment.project_id, upper(btrim(payment.currency)) AS currency,
                          SUM(payment.amount) AS total, count(*) AS payment_count
                   FROM client_payments payment
                   WHERE payment.status = 'confirmed'
                     AND (CAST(:date_from AS DATE) IS NULL OR payment.payment_date >= CAST(:date_from AS DATE))
                     AND (CAST(:date_to AS DATE) IS NULL OR payment.payment_date <= CAST(:date_to AS DATE))
                   GROUP BY payment.project_id, upper(btrim(payment.currency))
                   ORDER BY payment.project_id, currency"""),
            params,
        ).mappings().all()

    by_project: dict[int, dict[str, Any]] = {}
    for row in rows:
        counts = {
            "confirmed_paid": int(row["confirmed_paid_count"]),
            "payment_unverified": int(row["payment_unverified_count"]),
            "needs_review": int(row["needs_review_count"]),
            "possible_duplicate": int(row["possible_duplicate_count"]),
            "duplicate": int(row["duplicate_count"]),
            "rejected": int(row["rejected_count"]),
        }
        if status != "all" and counts[status] == 0:
            continue
        by_project[int(row["id"])] = {"project_id": int(row["id"]), "project_name": row["name"],
            "created_at": row["created_at"].isoformat(), "counts": counts,
            "amount_check_count": int(row["amount_check_count"]), "totals_by_currency": [],
            "received_from_client_by_currency": []}
    currency_totals: dict[int, dict[str, dict[str, Decimal | None]]] = {}
    for row in totals:
        category = row["category"]
        currency = row["currency"]
        project_id = int(row["project_id"])
        currency_totals.setdefault(project_id, {}).setdefault(currency, {"confirmed_paid": None, "payment_unverified": None})[category] = row["total"]
    for project_id, summary in by_project.items():
        summary["totals_by_currency"] = [
            {
                "currency": currency,
                "confirmed_paid": str(values["confirmed_paid"]) if values["confirmed_paid"] is not None else "0",
                "payment_unverified": str(values["payment_unverified"]) if values["payment_unverified"] is not None else "0",
            }
            for currency, values in sorted(currency_totals.get(project_id, {}).items())
        ]
    for row in client_totals:
        summary = by_project.get(int(row["project_id"]))
        if summary is not None:
            summary["received_from_client_by_currency"].append({
                "currency": row["currency"], "total": str(row["total"]),
                "payment_count": int(row["payment_count"]),
            })
    return sorted(by_project.values(), key=lambda item: (item["created_at"], item["project_id"]), reverse=True)


def get_project_summary(
    project_id: int,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict[str, Any]:
    for summary in list_project_summaries(date_from, date_to):
        if summary["project_id"] == project_id:
            return summary
    with engine.connect() as connection:
        exists = connection.execute(text("SELECT 1 FROM projects WHERE id = :id"), {"id": project_id}).first()
    if not exists:
        raise ProjectStoreError("project_not_found", 404)
    return {
        "project_id": project_id,
        "project_name": "",
        "created_at": None,
        "counts": {category: 0 for category in sorted(STATUS_CATEGORIES)},
        "amount_check_count": 0,
        "totals_by_currency": [],
        "received_from_client_by_currency": [],
    }


def _validate_filters(date_from: date | None, date_to: date | None, status: str) -> None:
    if date_from and date_to and date_from > date_to:
        raise ProjectStoreError("invalid_date_range", 422)
    if status != "all" and status not in STATUS_CATEGORIES:
        raise ProjectStoreError("invalid_summary_status", 422)
