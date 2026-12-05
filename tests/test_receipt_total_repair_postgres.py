"""Optional database integration test against an isolated PostgreSQL database."""

import json
import os
import unittest
from decimal import Decimal

from test_receipt_total_repair import cached_row


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "requires isolated PostgreSQL")
class RepairDatabaseTests(unittest.TestCase):
    def test_dry_run_apply_audit_manual_preservation_and_idempotence(self):
        from sqlalchemy import create_engine, text
        from shared.repair_receipt_totals import repair

        engine = create_engine(os.environ["TEST_DATABASE_URL"])
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                # Temporary tables cannot affect any existing application tables.
                connection.execute(text("""CREATE TEMP TABLE media_files (id bigint PRIMARY KEY);
                    CREATE TEMP TABLE processing_jobs (media_file_id bigint, status text);
                    CREATE TEMP TABLE receipt_extractions (
                        id bigint PRIMARY KEY, media_file_id bigint, schema_version text,
                        created_at timestamptz DEFAULT now(), updated_at timestamptz DEFAULT now(),
                        payable_total numeric(18,4), currency char(3), amount_candidate text,
                        amount_role text, amount_confidence text, receipt_breakdown jsonb,
                        raw_output jsonb);
                    CREATE TEMP TABLE receipt_reviews (
                        media_file_id bigint PRIMARY KEY, status text, confirmation_source text,
                        updated_by_subject text, payable_total numeric(18,4), currency char(3),
                        updated_at timestamptz DEFAULT now());
                    CREATE TEMP TABLE receipt_review_events (
                        media_file_id bigint, reviewer_subject text, reviewer_email text,
                        action text CHECK (action IN ('correction_saved', 'confirmed', 'reprocessing_requested')),
                        before_state jsonb, after_state jsonb);
                """))
                for media_id in (1, 2, 3):
                    connection.execute(text("INSERT INTO media_files VALUES (:id)"), {"id": media_id})
                    connection.execute(text("""INSERT INTO receipt_extractions
                        (id, media_file_id, schema_version, payable_total, currency,
                         amount_candidate, amount_role, amount_confidence, receipt_breakdown, raw_output)
                        VALUES (:id, :id, 'receipt-v2', 349, 'UAH', '349', 'payable_total',
                                'high', '[]', CAST(:raw AS JSONB))"""),
                                       {"id": media_id, "raw": json.dumps(cached_row()["raw_output"])})
                    connection.execute(text("""INSERT INTO receipt_reviews
                        (media_file_id, status, confirmation_source, updated_by_subject, payable_total, currency)
                        VALUES (:id, 'confirmed', :source, :subject, :amount, 'UAH')"""),
                                       {"id": media_id, "source": "reviewer" if media_id == 2 else "automatic_extraction",
                                        "subject": "user:123" if media_id == 2 else "system:extraction",
                                        "amount": 3500 if media_id == 2 else 349})
                connection.execute(text("INSERT INTO processing_jobs VALUES (3, 'processing')"))
                expected = {"extractions": 2, "automatic_reviews": 1, "preserved_reviews": 1}
                self.assertEqual(repair(connection), expected)
                self.assertEqual(connection.execute(text("SELECT count(*) FROM receipt_review_events")).scalar(), 0)
                self.assertEqual(connection.execute(text("SELECT payable_total FROM receipt_reviews WHERE media_file_id=1")).scalar(), Decimal(349))
                self.assertEqual(repair(connection, apply=True), expected)
                self.assertEqual(connection.execute(text("SELECT payable_total FROM receipt_reviews ORDER BY media_file_id")).scalars().all(),
                                 [Decimal(3498), Decimal(3500), Decimal(349)])
                self.assertEqual(connection.execute(text("SELECT count(*) FROM receipt_review_events")).scalar(), 2)
                event = connection.execute(text("SELECT before_state, after_state FROM receipt_review_events WHERE media_file_id=1")).first()
                self.assertEqual(Decimal(event[0]["review_total"]), Decimal(349))
                self.assertEqual(Decimal(event[1]["review_total"]), Decimal(3498))
                self.assertEqual(repair(connection, apply=True), {key: 0 for key in expected})
                # Reproduce v1: extraction fixed, automatic review left behind because
                # a human requested a retry (without editing any receipt fields).
                connection.execute(text("UPDATE receipt_reviews SET payable_total=349 WHERE media_file_id=1"))
                connection.execute(text("""UPDATE receipt_review_events SET after_state =
                    jsonb_set(after_state, '{repair}', '"full_evidence_total_v1"')
                    WHERE media_file_id=1"""))
                connection.execute(text("""INSERT INTO receipt_review_events VALUES
                    (1, 'user:123', 'test@example.com', 'reprocessing_requested', '{}', '{}')"""))
                residual = {"extractions": 0, "automatic_reviews": 1, "preserved_reviews": 0}
                self.assertEqual(repair(connection), residual)
                self.assertEqual(repair(connection, apply=True), residual)
                self.assertEqual(connection.execute(text("SELECT payable_total FROM receipt_reviews WHERE media_file_id=1")).scalar(), Decimal(3498))
                self.assertEqual(repair(connection, apply=True), {key: 0 for key in expected})
            finally:
                transaction.rollback()
        engine.dispose()
