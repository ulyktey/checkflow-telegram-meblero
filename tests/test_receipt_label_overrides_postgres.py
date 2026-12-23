"""Integration checks against an explicitly selected disposable PostgreSQL database."""
import os
import unittest
from uuid import uuid4


@unittest.skipUnless(os.environ.get("RUN_RECEIPT_LABEL_POSTGRES_TESTS") == "1", "requires isolated PostgreSQL")
class ReceiptLabelOverridesTests(unittest.TestCase):
    def setUp(self):
        from sqlalchemy import text
        from shared.audit import engine
        self.text, self.engine = text, engine
        self.key = "testlabel" + uuid4().hex[:12]
        self.old, self.new = self.key + "old", self.key + "new"
        self.chat = self.key
        with engine.begin() as db:
            db.execute(text("INSERT INTO telegram_connection(id) VALUES (1) ON CONFLICT DO NOTHING"))
            self.pid = db.execute(text("INSERT INTO projects(name,normalized_name) VALUES (:n,:n) RETURNING id"), {"n": self.key}).scalar_one()
            self.m1 = db.execute(text("INSERT INTO telegram_messages(connection_id,chat_id,message_id,sent_at,text) VALUES (1,:chat,1,now(),:body) RETURNING id"), {"chat": self.chat, "body": f"{self.key} ({self.old})"}).scalar_one()
            self.m2 = db.execute(text("INSERT INTO telegram_messages(connection_id,chat_id,message_id,sent_at,text) VALUES (1,:chat,2,now(),:body) RETURNING id"), {"chat": self.chat, "body": f"Текст ({self.old})"}).scalar_one()
            self.m3 = db.execute(text("INSERT INTO telegram_messages(connection_id,chat_id,message_id,sent_at,text) VALUES (1,:chat,3,now(),:body) RETURNING id"), {"chat": self.chat, "body": f"Оплата ({self.old})"}).scalar_one()
            self.i1 = db.execute(text("INSERT INTO media_files(telegram_message_id,telegram_media_id,storage_key,project_id) VALUES (:m,'one','one',:p) RETURNING id"), {"m": self.m1, "p": self.pid}).scalar_one()
            self.i2 = db.execute(text("INSERT INTO media_files(telegram_message_id,telegram_media_id,storage_key,project_id) VALUES (:m,'two','two',:p) RETURNING id"), {"m": self.m1, "p": self.pid}).scalar_one()
            self.tid = db.execute(text("INSERT INTO text_receipts(telegram_message_row_id,project_id,payable_total) VALUES (:m,:p,10) RETURNING id"), {"m": self.m2, "p": self.pid}).scalar_one()
            self.cid = db.execute(text("INSERT INTO client_payments(telegram_message_row_id,project_id,amount,payment_date) VALUES (:m,:p,10,current_date) RETURNING id"), {"m": self.m3, "p": self.pid}).scalar_one()

    def tearDown(self):
        with self.engine.begin() as db:
            db.execute(self.text("DELETE FROM client_payments WHERE id=:id"), {"id": self.cid})
            db.execute(self.text("DELETE FROM text_receipts WHERE id=:id"), {"id": self.tid})
            db.execute(self.text("DELETE FROM media_files WHERE id IN (:a,:b)"), {"a": self.i1, "b": self.i2})
            db.execute(self.text("DELETE FROM telegram_messages WHERE chat_id=:chat"), {"chat": self.chat})
            db.execute(self.text("DELETE FROM projects WHERE id=:id"), {"id": self.pid})
            db.execute(self.text("DELETE FROM bot_labels WHERE normalized_name IN (:old,:new)"), {"old": self.old, "new": self.new})

    def test_image_override_is_individual_filterable_and_preserves_telegram(self):
        from shared.project_store import add_receipt_label, edit_receipt_label, list_project_receipts
        edit_receipt_label("image", self.i1, self.old, self.new)
        records = list_project_receipts(self.pid)
        by_id = {r["media_id"]: r for r in records if r["source_type"] == "image"}
        self.assertEqual(by_id[self.i1]["labels"], [self.new])
        self.assertEqual(by_id[self.i2]["labels"], [self.old])
        self.assertIn(f"({self.old})", by_id[self.i1]["source_text"])
        filtered = list_project_receipts(self.pid, label=self.old)
        self.assertFalse(any(r["media_id"] == self.i1 for r in filtered))
        self.assertTrue(any(r["media_id"] == self.i2 for r in filtered))
        self.assertTrue(any(r["media_id"] == self.i1 for r in list_project_receipts(self.pid, label=self.new)))
        edit_receipt_label("image", self.i1, self.new, None)
        self.assertEqual(next(r for r in list_project_receipts(self.pid) if r["media_id"] == self.i1)["labels"], [])
        add_receipt_label("image", self.i1, self.old)
        self.assertEqual(next(r for r in list_project_receipts(self.pid) if r["media_id"] == self.i1)["labels"], [self.old])

    def test_text_and_payment_remove_only_the_selected_record(self):
        from shared.project_store import edit_receipt_label, list_project_receipts
        edit_receipt_label("text", self.tid, self.old, None)
        edit_receipt_label("client_payment", self.cid, self.old, self.new)
        records = list_project_receipts(self.pid)
        text_row = next(r for r in records if r["text_receipt_id"] == self.tid)
        payment = next(r for r in records if r["client_payment_id"] == self.cid)
        self.assertEqual(text_row["labels"], [])
        self.assertEqual(payment["labels"], [self.new])
        self.assertNotIn(self.cid, [r["client_payment_id"] for r in list_project_receipts(self.pid, label=self.old)])
        self.assertIn(self.cid, [r["client_payment_id"] for r in list_project_receipts(self.pid, label=self.new)])
        with self.engine.connect() as db:
            source = db.execute(self.text("SELECT text FROM telegram_messages WHERE id=:id"), {"id": self.m3}).scalar_one()
        self.assertIn(f"({self.old})", source)

    def test_history_view_respects_removed_source_labels(self):
        from shared.project_store import edit_receipt_label
        for source, receipt_id in (("image", self.i1), ("image", self.i2), ("text", self.tid), ("client_payment", self.cid)):
            edit_receipt_label(source, receipt_id, self.old, None)
        with self.engine.connect() as db:
            count = db.execute(self.text("SELECT count(*) FROM bot_historical_project_labels WHERE project_id=:id AND normalized_name=:label"), {"id": self.pid, "label": self.old}).scalar_one()
        self.assertEqual(count, 0)

    def test_edit_requires_explicit_replacement_or_null(self):
        from pydantic import ValidationError
        from app.project_routes import ReceiptLabelEditInput
        with self.assertRaises(ValidationError):
            ReceiptLabelEditInput(label=self.old)
        self.assertIsNone(ReceiptLabelEditInput(label=self.old, replacement=None).replacement)

    def test_stale_edit_is_rejected_and_other_labels_are_kept(self):
        from shared.project_store import ProjectStoreError, edit_receipt_label, list_project_receipts
        edit_receipt_label("image", self.i1, self.old, self.new)
        with self.assertRaises(ProjectStoreError) as error:
            edit_receipt_label("image", self.i1, self.old, None)
        self.assertEqual(error.exception.code, "receipt_label_not_found")
        self.assertEqual(next(r for r in list_project_receipts(self.pid) if r["media_id"] == self.i1)["labels"], [self.new])
