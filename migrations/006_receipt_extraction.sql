CREATE TABLE IF NOT EXISTS receipt_extractions (
    id BIGSERIAL PRIMARY KEY,
    media_file_id BIGINT NOT NULL REFERENCES media_files(id) ON DELETE CASCADE,
    schema_version TEXT NOT NULL,
    image_sha256 CHAR(64) NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    provider_response_id TEXT,
    document_type TEXT NOT NULL CHECK (document_type IN ('receipt', 'invoice', 'order_confirmation', 'other', 'unknown')),
    receipt_date DATE,
    amount_candidate TEXT,
    amount_role TEXT NOT NULL CHECK (amount_role IN ('payable_total', 'subtotal', 'tax', 'tendered_cash', 'change', 'unknown')),
    amount_confidence TEXT NOT NULL CHECK (amount_confidence IN ('high', 'medium', 'low', 'unknown')),
    payable_total NUMERIC(18, 4),
    currency CHAR(3),
    printed_project_label TEXT,
    payment_mark TEXT NOT NULL CHECK (payment_mark IN ('paid', 'unpaid', 'partial', 'unknown')),
    evidence_text TEXT NOT NULL DEFAULT '',
    uncertainty_reason TEXT,
    validation_warnings JSONB NOT NULL DEFAULT '[]'::jsonb,
    raw_output JSONB NOT NULL,
    review_status TEXT NOT NULL DEFAULT 'unconfirmed' CHECK (review_status = 'unconfirmed'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (media_file_id, schema_version),
    CHECK (payable_total IS NULL OR payable_total >= 0)
);

CREATE INDEX IF NOT EXISTS ix_receipt_extractions_recent
    ON receipt_extractions (created_at DESC);

CREATE INDEX IF NOT EXISTS ix_processing_jobs_status_updated
    ON processing_jobs (status, updated_at DESC);
