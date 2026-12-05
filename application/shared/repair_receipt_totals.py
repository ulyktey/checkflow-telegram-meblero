"""Repair the legacy three-digit evidence parser using cached provider output.

No provider requests are made. Defaults to a dry run; --apply commits atomically.
"""

from __future__ import annotations

import argparse
import json
import re
from decimal import Decimal
from typing import Any

from shared.receipt_extraction import (
    ExtractionError,
    _labeled_total_from_evidence,
    _normalize_labeled_amount,
    validate_model_output,
)

# Intentionally reproduce the defective parser to identify only its historical damage.
LEGACY_TOTAL = re.compile(
    r"(?:всього\s+до\s+сплати|всього\s+з\s+пдв|всього\s+на\s+суму|"
    r"до\s+сплати|к\s+оплате|итого\s+к\s+оплате|итого|total|всього|сумма\s+к\s+оплате)"
    r"\s*[:=]?\s*(\d{1,3}(?:[ .]\d{3})*(?:[,.]\d{1,4})?|\d{1,14}(?:[,.]\d{1,4})?)",
    re.IGNORECASE,
)
MAX_AMOUNT = Decimal("99999999999999.9999")


def legacy_total(evidence: str) -> Decimal | None:
    values = {
        Decimal(_normalize_labeled_amount(match.group(1)))
        for match in LEGACY_TOTAL.finditer(evidence)
    }
    values = {value for value in values if 0 <= value <= MAX_AMOUNT}
    return next(iter(values)) if len(values) == 1 else None


def repair_candidate(row: dict[str, Any]) -> dict[str, Any] | None:
    """Require both the exact old-parser result and a complete new validated total."""
    raw = row["raw_output"]
    try:
        result = validate_model_output(raw)
    except ExtractionError:
        return None
    new_total = result["payable_total"]
    old_total = row["payable_total"]
    if (
        new_total is None or old_total is None or new_total == old_total
        or new_total > MAX_AMOUNT or result["currency"] != (row["currency"] or "").strip()
    ):
        return None
    legacy_amounts = []
    for item in raw["receipts"]:
        recovered = legacy_total(item["evidence_text"])
        evidence = item["evidence_text"]
        if recovered is None and len(raw["receipts"]) == 1:
            evidence = raw["evidence_text"]
            recovered = legacy_total(evidence)
        if recovered is not None and _labeled_total_from_evidence(evidence) is None:
            # Conflicting or malformed evidence must never be repaired from a model guess.
            return None
        if recovered is None:
            # An unaffected component must still agree with its original high-confidence value.
            if item["amount_role"] != "payable_total" or item["amount_confidence"] != "high":
                return None
            value = (item["amount_candidate"] or "").strip().replace(" ", "").replace(",", ".")
            if not re.fullmatch(r"\d+(?:\.\d{1,4})?", value):
                return None
            recovered = Decimal(value)
        legacy_amounts.append(recovered)
    if sum(legacy_amounts, Decimal(0)) != old_total:
        return None
    return result


def review_can_follow(review: dict[str, Any] | None, row: dict[str, Any], human_events: bool) -> bool:
    return bool(
        review and not human_events and review["status"] == "confirmed"
        and review["confirmation_source"] == "automatic_extraction"
        and review["updated_by_subject"] == "system:extraction"
        and review["payable_total"] == row["payable_total"]
        and review["currency"] == row["currency"]
    )


def repair(connection, *, apply: bool = False) -> dict[str, int]:
    from sqlalchemy import text

    counts = {"extractions": 0, "automatic_reviews": 0, "preserved_reviews": 0}
    ids = connection.execute(text("""
        SELECT DISTINCT media_file_id FROM receipt_extractions
        WHERE schema_version = 'receipt-v2' ORDER BY media_file_id
    """)).scalars().all()
    for media_id in ids:
        # Same lock order as review endpoints, protecting concurrent manual edits/deletion.
        if not connection.execute(text("SELECT id FROM media_files WHERE id = :id FOR UPDATE"),
                                  {"id": media_id}).first():
            continue
        if connection.execute(text("""SELECT 1 FROM processing_jobs
                WHERE media_file_id = :id AND status IN ('queued', 'processing', 'retry_wait')"""),
                              {"id": media_id}).first():
            continue
        row = connection.execute(text("""SELECT * FROM receipt_extractions
                WHERE media_file_id = :id ORDER BY created_at DESC, id DESC LIMIT 1 FOR UPDATE"""),
                                 {"id": media_id}).mappings().first()
        if not row or row["schema_version"] != "receipt-v2":
            continue
        review = connection.execute(text("SELECT * FROM receipt_reviews WHERE media_file_id = :id FOR UPDATE"),
                                    {"id": media_id}).mappings().first()
        human_events = bool(connection.execute(text("""SELECT 1 FROM receipt_review_events
                WHERE media_file_id = :id AND reviewer_subject NOT LIKE 'system:%'
                  AND action <> 'reprocessing_requested' LIMIT 1"""),
                                              {"id": media_id}).first())
        result = repair_candidate(dict(row))
        extraction_changed = result is not None
        source_row = dict(row)
        if result is None and review:
            # v1 repaired the extraction but incorrectly treated a retry request as
            # a human correction. Recover its original total from the immutable audit.
            previous_repairs = connection.execute(text("""SELECT before_state, after_state
                    FROM receipt_review_events WHERE media_file_id = :id
                      AND reviewer_subject = 'system:receipt-total-repair'
                      AND after_state->>'repair' = 'full_evidence_total_v1'"""),
                                                  {"id": media_id}).mappings().all()
            for event in previous_repairs:
                previous = event["before_state"].get("extraction_total")
                corrected = event["after_state"].get("extraction_total")
                if previous is None or corrected is None:
                    continue
                if Decimal(corrected) != row["payable_total"]:
                    continue
                historical_row = {**dict(row), "payable_total": Decimal(previous)}
                candidate = repair_candidate(historical_row)
                if (candidate is not None and candidate["payable_total"] == row["payable_total"]
                        and review_can_follow(dict(review), historical_row, human_events)):
                    result, source_row = candidate, historical_row
                    break
        if result is None:
            continue
        follow = review_can_follow(dict(review) if review else None, source_row, human_events)
        counts["extractions"] += int(extraction_changed)
        counts["automatic_reviews"] += int(follow)
        counts["preserved_reviews"] += int(bool(review) and not follow)
        if not apply:
            continue
        before = {"extraction_total": str(row["payable_total"]),
                  "amount_candidate": row["amount_candidate"],
                  "receipt_breakdown": row["receipt_breakdown"],
                  "review_total": str(review["payable_total"]) if review and review["payable_total"] is not None else None}
        if extraction_changed:
            connection.execute(text("""UPDATE receipt_extractions SET
                payable_total = :total, amount_candidate = :candidate,
                amount_role = :role, amount_confidence = :confidence,
                receipt_breakdown = CAST(:breakdown AS JSONB), updated_at = now() WHERE id = :id"""),
                           {"id": row["id"], "total": result["payable_total"],
                            "candidate": result["amount_candidate"], "role": result["amount_role"],
                            "confidence": result["amount_confidence"],
                            "breakdown": json.dumps(result["receipt_breakdown"], default=str, ensure_ascii=False)})
        if follow:
            connection.execute(text("""UPDATE receipt_reviews SET payable_total = :total,
                    updated_at = now() WHERE media_file_id = :id"""),
                               {"id": media_id, "total": result["payable_total"]})
        after = {"extraction_total": str(result["payable_total"]),
                 "amount_candidate": result["amount_candidate"],
                 "receipt_breakdown": result["receipt_breakdown"],
                 "review_total": str(result["payable_total"]) if follow else before["review_total"],
                 "repair": "full_evidence_total_v2", "automatic_review_updated": follow}
        connection.execute(text("""INSERT INTO receipt_review_events
                (media_file_id, reviewer_subject, reviewer_email, action, before_state, after_state)
                VALUES (:id, 'system:receipt-total-repair', 'automatic@receipt-inbox.local',
                        'correction_saved', CAST(:before AS JSONB), CAST(:after AS JSONB))"""),
                           {"id": media_id, "before": json.dumps(before, default=str, ensure_ascii=False),
                            "after": json.dumps(after, default=str, ensure_ascii=False)})
        print(json.dumps({"media_id": media_id, "old_review_total": before["review_total"],
                          "new_total": str(result["payable_total"]),
                          "automatic_review_updated": follow}))
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    from shared.audit import engine

    with engine.begin() as connection:
        counts = repair(connection, apply=args.apply)
    print(json.dumps({"applied": args.apply, **counts}))
    # Check every latest cached result after commit, including records not repaired.
    from sqlalchemy import text

    checked, mismatches = 0, 0
    with engine.connect() as connection:
        rows = connection.execute(text("""SELECT DISTINCT ON (extraction.media_file_id)
                extraction.media_file_id, extraction.raw_output, review.payable_total AS review_total,
                review.confirmation_source, review.status
                FROM receipt_extractions extraction
                LEFT JOIN receipt_reviews review ON review.media_file_id = extraction.media_file_id
                ORDER BY extraction.media_file_id, extraction.created_at DESC, extraction.id DESC""")).mappings().all()
        for row in rows:
            checked += 1
            try:
                result = validate_model_output(row["raw_output"])
            except ExtractionError:
                continue
            if (row["status"] == "confirmed" and result["payable_total"] is not None
                    and row["review_total"] != result["payable_total"]):
                mismatches += 1
                print(json.dumps({"remaining_mismatch_media_id": row["media_file_id"],
                                  "review_total": str(row["review_total"]),
                                  "validated_total": str(result["payable_total"]),
                                  "confirmation_source": row["confirmation_source"]}))
    print(json.dumps({"checked_cached_receipts": checked, "remaining_review_mismatches": mismatches}))


if __name__ == "__main__":
    main()
