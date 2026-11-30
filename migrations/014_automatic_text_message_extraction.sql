CREATE TABLE IF NOT EXISTS text_message_analyses (
    telegram_message_row_id BIGINT PRIMARY KEY
        REFERENCES telegram_messages(id) ON DELETE CASCADE,
    state TEXT NOT NULL DEFAULT 'processing'
        CHECK (state IN ('processing', 'complete', 'failed')),
    classification TEXT
        CHECK (classification IS NULL OR classification IN ('expense', 'not_expense', 'unclear')),
    confidence TEXT
        CHECK (confidence IS NULL OR confidence IN ('high', 'medium', 'low')),
    amount_candidate NUMERIC(18, 4),
    amount_evidence TEXT,
    project_label TEXT,
    project_evidence TEXT,
    payment_mark TEXT
        CHECK (payment_mark IS NULL OR payment_mark IN ('paid', 'unpaid', 'partial', 'unknown')),
    evidence_text TEXT,
    model TEXT,
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    lease_expires_at TIMESTAMPTZ,
    retry_at TIMESTAMPTZ,
    error_code TEXT,
    analyzed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_text_message_analyses_retry
    ON text_message_analyses (retry_at, updated_at)
    WHERE state IN ('processing', 'failed');

ALTER TABLE projects DROP CONSTRAINT IF EXISTS projects_created_from_check;
ALTER TABLE projects ADD CONSTRAINT projects_created_from_check
    CHECK (created_from IN ('reviewer', 'telegram_label', 'telegram_text'));
