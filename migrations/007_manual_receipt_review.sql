CREATE TABLE IF NOT EXISTS receipt_reviews (
    media_file_id BIGINT PRIMARY KEY REFERENCES media_files(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'confirmed', 'rejected', 'possible_duplicate', 'duplicate')),
    document_type TEXT CHECK (document_type IS NULL OR document_type IN ('receipt', 'invoice', 'order_confirmation', 'other', 'unknown')),
    receipt_date DATE,
    payable_total NUMERIC(18, 4) CHECK (payable_total IS NULL OR payable_total >= 0),
    currency CHAR(3),
    payment_mark TEXT CHECK (payment_mark IS NULL OR payment_mark IN ('paid', 'unpaid', 'partial', 'unknown')),
    project_id BIGINT REFERENCES projects(id) ON DELETE SET NULL,
    duplicate_of_media_id BIGINT REFERENCES media_files(id) ON DELETE SET NULL,
    confirmed_at TIMESTAMPTZ,
    updated_by_subject TEXT,
    updated_by_email TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (duplicate_of_media_id IS NULL OR duplicate_of_media_id <> media_file_id)
);

CREATE INDEX IF NOT EXISTS ix_receipt_reviews_status_updated
    ON receipt_reviews (status, updated_at DESC);

CREATE TABLE IF NOT EXISTS receipt_review_events (
    id BIGSERIAL PRIMARY KEY,
    media_file_id BIGINT NOT NULL REFERENCES media_files(id) ON DELETE CASCADE,
    reviewer_subject TEXT NOT NULL,
    reviewer_email TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('correction_saved', 'confirmed', 'rejected', 'marked_possible_duplicate', 'duplicate_resolved')),
    before_state JSONB NOT NULL,
    after_state JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_receipt_review_events_media_created
    ON receipt_review_events (media_file_id, created_at DESC);

CREATE OR REPLACE FUNCTION prevent_receipt_review_event_mutation() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'receipt review events are append-only';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_receipt_review_events_append_only ON receipt_review_events;
CREATE TRIGGER trg_receipt_review_events_append_only
    BEFORE UPDATE OR DELETE ON receipt_review_events
    FOR EACH ROW EXECUTE FUNCTION prevent_receipt_review_event_mutation();
