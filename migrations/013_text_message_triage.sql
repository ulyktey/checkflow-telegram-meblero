ALTER TABLE telegram_messages
    ADD COLUMN IF NOT EXISTS triage_status TEXT NOT NULL DEFAULT 'pending';

DO $$ BEGIN
    ALTER TABLE telegram_messages ADD CONSTRAINT ck_telegram_message_triage_status
        CHECK (triage_status IN ('pending', 'ignored', 'added_as_receipt'));
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

CREATE INDEX IF NOT EXISTS ix_telegram_messages_pending_text
    ON telegram_messages (sent_at DESC, id DESC)
    WHERE triage_status = 'pending';

CREATE TABLE IF NOT EXISTS text_receipts (
    id BIGSERIAL PRIMARY KEY,
    telegram_message_row_id BIGINT NOT NULL UNIQUE
        REFERENCES telegram_messages(id) ON DELETE RESTRICT,
    project_id BIGINT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
    payable_total NUMERIC(18, 4) NOT NULL CHECK (payable_total >= 0),
    currency CHAR(3) NOT NULL DEFAULT 'UAH' CHECK (currency = 'UAH'),
    receipt_date DATE,
    status TEXT NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed', 'rejected')),
    payment_mark TEXT NOT NULL DEFAULT 'paid' CHECK (payment_mark IN ('paid', 'unpaid', 'partial', 'unknown')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_text_receipts_project_date
    ON text_receipts (project_id, receipt_date DESC, id DESC);
