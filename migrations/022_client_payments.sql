ALTER TABLE telegram_messages
    DROP CONSTRAINT IF EXISTS ck_telegram_message_triage_status;
ALTER TABLE telegram_messages
    ADD CONSTRAINT ck_telegram_message_triage_status
    CHECK (triage_status IN ('pending', 'ignored', 'added_as_receipt', 'added_as_client_payment'));

ALTER TABLE text_message_analyses
    DROP CONSTRAINT IF EXISTS text_message_analyses_classification_check;
ALTER TABLE text_message_analyses
    ADD CONSTRAINT text_message_analyses_classification_check
    CHECK (classification IS NULL OR classification IN ('expense', 'client_payment', 'not_expense', 'unclear'));

ALTER TABLE text_message_analyses
    ADD COLUMN IF NOT EXISTS client_payment_kind TEXT;
DO $$ BEGIN
    ALTER TABLE text_message_analyses ADD CONSTRAINT ck_text_analysis_client_payment_kind
        CHECK (client_payment_kind IS NULL OR client_payment_kind IN ('advance', 'client_payment'));
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS client_payments (
    id BIGSERIAL PRIMARY KEY,
    telegram_message_row_id BIGINT NOT NULL UNIQUE
        REFERENCES telegram_messages(id) ON DELETE RESTRICT,
    project_id BIGINT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
    amount NUMERIC(18, 4) NOT NULL CHECK (amount > 0),
    currency CHAR(3) NOT NULL DEFAULT 'UAH' CHECK (currency = 'UAH'),
    payment_kind TEXT NOT NULL DEFAULT 'client_payment'
        CHECK (payment_kind IN ('advance', 'client_payment')),
    payment_date DATE NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed', 'rejected')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_client_payments_project_date
    ON client_payments (project_id, payment_date DESC, id DESC);
