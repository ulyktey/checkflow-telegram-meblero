"""Integration checks against an explicitly selected disposable PostgreSQL database."""
import os
import unittest
from uuid import uuid4


@unittest.skipUnless(os.environ.get("RUN_MERGED_PROJECT_POSTGRES_TESTS") == "1", "requires isolated PostgreSQL")
class MergedProjectDeletionTests(unittest.TestCase):
    def setUp(self):
        from sqlalchemy import text
        from shared.audit import engine
        self.text, self.engine = text, engine
        self.key = "merge-test-" + uuid4().hex
        with engine.begin() as db:
            self.source = db.execute(text("INSERT INTO projects(name,normalized_name,is_archived) VALUES (:n,:n,true) RETURNING id"), {"n": self.key}).scalar_one()
            self.target = db.execute(text("INSERT INTO projects(name,normalized_name) VALUES (:n,:n) RETURNING id"), {"n": self.key + '-target'}).scalar_one()
            db.execute(text("INSERT INTO project_merge_history(source_project_id,target_project_id,source_name,labels) VALUES (:s,:t,:n,ARRAY['реклама'])"), {"s": self.source, "t": self.target, "n": self.key})

    def tearDown(self):
        with self.engine.begin() as db:
            db.execute(self.text("DELETE FROM text_receipts WHERE project_id IN (:s,:t)"), {"s": self.source, "t": self.target})
            db.execute(self.text("DELETE FROM telegram_messages WHERE chat_id=:chat"), {"chat": self.key})
            db.execute(self.text("DELETE FROM project_merge_history WHERE source_project_id=:s"), {"s": self.source})
            db.execute(self.text("DELETE FROM projects WHERE id IN (:s,:t)"), {"s": self.source, "t": self.target})

    def test_deleting_archived_merged_project_keeps_destination_receipts_and_history(self):
        from shared.project_store import delete_project
        with self.engine.begin() as db:
            db.execute(self.text("INSERT INTO telegram_connection(id) VALUES (1) ON CONFLICT DO NOTHING"))
            mid = db.execute(self.text("INSERT INTO telegram_messages(connection_id,chat_id,message_id,sent_at,text) VALUES (1,:chat,1,now(),'чек') RETURNING id"), {"chat": self.key}).scalar_one()
            rid = db.execute(self.text("INSERT INTO text_receipts(telegram_message_row_id,project_id,payable_total,receipt_labels) VALUES (:m,:p,100,ARRAY['реклама']) RETURNING id"), {"m": mid, "p": self.target}).scalar_one()
        delete_project(self.source)
        with self.engine.connect() as db:
            self.assertIsNone(db.execute(self.text("SELECT id FROM projects WHERE id=:id"), {"id": self.source}).scalar())
            self.assertEqual(db.execute(self.text("SELECT project_id FROM text_receipts WHERE id=:id"), {"id": rid}).scalar_one(), self.target)
            history = db.execute(self.text("SELECT source_name,labels,target_project_id FROM project_merge_history WHERE source_project_id=:id"), {"id": self.source}).mappings().one()
            self.assertEqual(history['source_name'], self.key)
            self.assertEqual(history['labels'], ['реклама'])
            self.assertEqual(history['target_project_id'], self.target)

    def test_deleting_destination_keeps_historical_merge_record(self):
        from shared.project_store import delete_project
        delete_project(self.target)
        with self.engine.connect() as db:
            self.assertEqual(db.execute(self.text("SELECT target_project_id FROM project_merge_history WHERE source_project_id=:id"), {"id": self.source}).scalar_one(), self.target)
