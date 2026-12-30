"""Persistent claims, extracted suggestions, and automatic receipt creation for text messages."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from sqlalchemy import text

from shared.audit import engine
from shared.project_store import normalize_project_label
from shared.text_project_match import match_amount_first_project, project_name_without_labels


def claim_due_text_messages(limit: int = 3) -> list[dict[str, Any]]:
    with engine.begin() as connection:
        rows = connection.execute(
            text(
                """SELECT message.id, message.text, message.sent_at
                   FROM telegram_messages message
                   LEFT JOIN text_message_analyses analysis
                     ON analysis.telegram_message_row_id = message.id
                   WHERE message.connection_id = 1 AND message.triage_status = 'pending'
                     AND message.album_id IS NULL AND message.text IS NOT NULL AND btrim(message.text) <> ''
                     AND NOT EXISTS (SELECT 1 FROM media_files media WHERE media.telegram_message_id = message.id)
                     AND NOT EXISTS (
                         SELECT 1 FROM telegram_albums album
                         WHERE album.connection_id = message.connection_id AND album.chat_id = message.chat_id
                           AND album.label_evidence @> jsonb_build_array(
                               jsonb_build_object('message_id', message.message_id)
                           )
                     )
                     AND (analysis.telegram_message_row_id IS NULL OR
                          (analysis.attempt_count < 3 AND
                           ((analysis.state = 'failed' AND analysis.retry_at <= now()) OR
                            (analysis.state = 'processing' AND analysis.lease_expires_at <= now()))))
                   ORDER BY message.sent_at, message.id
                   LIMIT :limit FOR UPDATE OF message SKIP LOCKED"""),
            {"limit": max(1, min(limit, 10))},
        ).mappings().all()
        messages = []
        for row in rows:
            connection.execute(
                text(
                    """INSERT INTO text_message_analyses
                           (telegram_message_row_id, state, attempt_count, lease_expires_at,
                            retry_at, error_code, updated_at)
                       VALUES (:id, 'processing', 1, now() + interval '3 minutes',
                               now() + interval '3 minutes', NULL, now())
                       ON CONFLICT (telegram_message_row_id) DO UPDATE SET
                           state = 'processing', attempt_count = text_message_analyses.attempt_count + 1,
                           lease_expires_at = now() + interval '3 minutes',
                           retry_at = now() + interval '3 minutes', error_code = NULL, updated_at = now()"""),
                {"id": row["id"]},
            )
            messages.append({"id": int(row["id"]), "text": row["text"], "sent_at": row["sent_at"]})
    return messages


def save_text_analysis(message_id: int, output: dict[str, Any], model: str) -> bool:
    """Save a suggestion and auto-add only when all critical fields have literal evidence."""
    with engine.begin() as connection:
        message = connection.execute(
            text("SELECT text, sent_at FROM telegram_messages WHERE id = :id AND triage_status = 'pending' FOR UPDATE"),
            {"id": message_id},
        ).mappings().first()
        if not message:
            connection.execute(
                text("UPDATE text_message_analyses SET state = 'complete', lease_expires_at = NULL, updated_at = now() WHERE telegram_message_row_id = :id"),
                {"id": message_id},
            )
            return False

        amount = output["amount"]
        project_label = output["project_label"]
        classification = output["classification"]
        confidence = output["confidence"]
        amount_evidence = output["amount_evidence"]
        project_evidence = output["project_evidence"]
        client_payment_kind = output.get("client_payment_kind")
        # A literal existing project immediately after the amount is unambiguous even
        # when the model omitted the project or returned only medium confidence.
        if classification == "expense" and confidence in {"high", "medium"} and amount:
            projects = connection.execute(text("SELECT id, name, is_archived FROM projects")).mappings().all()
            matched = match_amount_first_project(message["text"], amount, projects)
            if matched:
                project_label, project_evidence, amount_evidence = matched
                confidence = "high"
        evidence_is_literal = bool(
            confidence == "high" and amount is not None and amount > 0
            and _amount_evidence_matches(amount, amount_evidence)
            and _evidence_matches(message["text"], amount_evidence)
            and project_label and _evidence_matches(message["text"], project_evidence)
            and normalize_project_label(project_label) == normalize_project_label(project_evidence)
        )
        auto_add_expense = classification == "expense" and evidence_is_literal
        auto_add_client_payment = classification == "client_payment" and evidence_is_literal and client_payment_kind in {"advance", "client_payment"}

        connection.execute(
            text(
                """UPDATE text_message_analyses SET state = 'complete', classification = :classification,
                       confidence = :confidence, amount_candidate = :amount,
                       amount_evidence = :amount_evidence, project_label = :project_label,
                       project_evidence = :project_evidence, payment_mark = :payment_mark,
                       client_payment_kind = :client_payment_kind,
                       evidence_text = :evidence, model = :model, error_code = NULL,
                       analyzed_at = now(), lease_expires_at = NULL, retry_at = NULL, updated_at = now()
                   WHERE telegram_message_row_id = :id"""),
            {"id": message_id, "classification": classification, "confidence": confidence,
             "amount": amount, "amount_evidence": amount_evidence, "project_label": project_label,
             "project_evidence": project_evidence, "payment_mark": output["payment_mark"],
             "client_payment_kind": client_payment_kind,
             "evidence": output["evidence_text"], "model": model},
        )

        if auto_add_expense or auto_add_client_payment:
            project_id = _find_or_create_project(connection, project_name_without_labels(project_label))
            if project_id is not None:
                if auto_add_expense:
                    connection.execute(
                        text(
                            """INSERT INTO text_receipts
                                   (telegram_message_row_id, project_id, payable_total, currency, receipt_date,
                                    status, payment_mark)
                               VALUES (:message_id, :project_id, :amount, 'UAH', :receipt_date,
                                       'confirmed', :payment_mark)
                               ON CONFLICT (telegram_message_row_id) DO NOTHING"""),
                        {"message_id": message_id, "project_id": project_id, "amount": amount,
                         "receipt_date": message["sent_at"].date(), "payment_mark": output["payment_mark"]},
                    )
                    triage_status = "added_as_receipt"
                else:
                    connection.execute(
                        text(
                            """INSERT INTO client_payments
                                   (telegram_message_row_id, project_id, amount, currency, payment_kind, payment_date)
                               VALUES (:message_id, :project_id, :amount, 'UAH', :payment_kind, :payment_date)
                               ON CONFLICT (telegram_message_row_id) DO NOTHING"""),
                        {"message_id": message_id, "project_id": project_id, "amount": amount,
                         "payment_kind": client_payment_kind, "payment_date": message["sent_at"].date()},
                    )
                    triage_status = "added_as_client_payment"
                connection.execute(
                    text("UPDATE telegram_messages SET triage_status = :status, updated_at = now() WHERE id = :id"),
                    {"id": message_id, "status": triage_status},
                )
                return True

        if (classification == "not_expense" and confidence == "high"
                and _evidence_matches(message["text"], output["evidence_text"])):
            connection.execute(
                text("UPDATE telegram_messages SET triage_status = 'ignored', updated_at = now() WHERE id = :id"),
                {"id": message_id},
            )
        return False


def fail_text_analysis(message_id: int, code: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """UPDATE text_message_analyses SET state = 'failed', error_code = :code,
                       lease_expires_at = NULL, retry_at = now() + interval '2 minutes', updated_at = now()
                   WHERE telegram_message_row_id = :id"""),
            {"id": message_id, "code": code[:80]},
        )


def retry_text_analysis(message_id: int) -> None:
    """Queue an explicit reviewer-requested reanalysis of a pending plain-text message."""
    with engine.begin() as connection:
        message = connection.execute(
            text(
                """SELECT id FROM telegram_messages
                   WHERE id = :id AND connection_id = 1 AND triage_status = 'pending'
                     AND album_id IS NULL AND text IS NOT NULL AND btrim(text) <> ''
                     AND NOT EXISTS (SELECT 1 FROM media_files WHERE telegram_message_id = telegram_messages.id)
                   FOR UPDATE"""
            ),
            {"id": message_id},
        ).first()
        if not message:
            raise ValueError("text_message_not_found")
        analysis = connection.execute(
            text("SELECT state, lease_expires_at FROM text_message_analyses WHERE telegram_message_row_id = :id FOR UPDATE"),
            {"id": message_id},
        ).mappings().first()
        if analysis and analysis["state"] == "processing" and analysis["lease_expires_at"]:
            if analysis["lease_expires_at"] > connection.execute(text("SELECT now()")).scalar_one():
                raise ValueError("analysis_in_progress")
        connection.execute(
            text(
                """INSERT INTO text_message_analyses
                       (telegram_message_row_id, state, attempt_count, lease_expires_at,
                        retry_at, error_code, updated_at)
                   VALUES (:id, 'failed', 0, NULL, now(), NULL, now())
                   ON CONFLICT (telegram_message_row_id) DO UPDATE SET
                       state = 'failed', attempt_count = 0, lease_expires_at = NULL,
                       retry_at = now(), error_code = NULL, updated_at = now()"""
            ),
            {"id": message_id},
        )


def list_ignored_text_messages(limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """SELECT message.id AS message_row_id, message.message_id, message.sent_at, message.text,
                          analysis.classification, analysis.confidence, analysis.evidence_text
                   FROM telegram_messages message
                   LEFT JOIN text_message_analyses analysis ON analysis.telegram_message_row_id = message.id
                   WHERE message.connection_id = 1 AND message.triage_status = 'ignored'
                     AND analysis.classification = 'not_expense' AND analysis.confidence = 'high'
                     AND message.album_id IS NULL AND message.text IS NOT NULL AND btrim(message.text) <> ''
                     AND NOT EXISTS (SELECT 1 FROM media_files media WHERE media.telegram_message_id = message.id)
                   ORDER BY message.sent_at DESC, message.id DESC
                   LIMIT :limit OFFSET :offset"""),
            {"limit": max(1, min(limit, 501)), "offset": max(0, offset)},
        ).mappings().all()
    return [
        {"message_row_id": int(row["message_row_id"]), "message_id": int(row["message_id"]),
         "sent_at": row["sent_at"].isoformat(), "text": row["text"],
         "classification": row["classification"], "confidence": row["confidence"],
         "evidence_text": row["evidence_text"]}
        for row in rows
    ]


def restore_ignored_text_message(message_row_id: int) -> None:
    with engine.begin() as connection:
        row = connection.execute(
            text("""UPDATE telegram_messages SET triage_status = 'pending', updated_at = now()
                   WHERE id = :id AND connection_id = 1 AND triage_status = 'ignored'
                     AND album_id IS NULL AND text IS NOT NULL AND btrim(text) <> ''
                     AND NOT EXISTS (SELECT 1 FROM media_files WHERE telegram_message_id = telegram_messages.id)
                   RETURNING id"""),
            {"id": message_row_id},
        ).first()
        if not row:
            raise ValueError("text_message_not_found")


def _find_or_create_project(connection, label: str) -> int | None:
    name = re.sub(r"\s+", " ", label).strip()
    normalized = normalize_project_label(name)
    if not normalized or len(name) > 120:
        return None
    connection.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:label, 0))"), {"label": normalized})
    project = connection.execute(
        text("SELECT id, is_archived FROM projects WHERE normalized_name = :label"), {"label": normalized}
    ).mappings().first()
    if project:
        return None if project["is_archived"] else int(project["id"])
    if connection.execute(text("SELECT 1 FROM deleted_project_labels WHERE normalized_name = :label"), {"label": normalized}).first():
        return None
    created = connection.execute(
        text("INSERT INTO projects (name, normalized_name, created_from) VALUES (:name, :label, 'telegram_text') RETURNING id"),
        {"name": name, "label": normalized},
    ).scalar_one()
    return int(created)


def _evidence_matches(source: str, evidence: str | None) -> bool:
    return bool(evidence and evidence.strip() and evidence.strip().casefold() in source.casefold())



def _amount_evidence_matches(amount: Decimal, evidence: str | None) -> bool:
    if not evidence or not evidence.strip():
        return False
    amount_text = format(amount.normalize(), "f")
    evidence_text = re.sub(r"\s+", "", evidence).replace(",", ".")
    return re.search(rf"(?<!\d){re.escape(amount_text)}(?!\d)", evidence_text) is not None
