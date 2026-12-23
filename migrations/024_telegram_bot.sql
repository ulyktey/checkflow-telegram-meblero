CREATE TABLE IF NOT EXISTS bot_sessions (
    user_id BIGINT PRIMARY KEY,
    state JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS bot_cursor (
    id BOOLEAN PRIMARY KEY DEFAULT TRUE CHECK (id),
    update_id BIGINT NOT NULL
);
CREATE TABLE IF NOT EXISTS bot_labels (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 80 AND name !~ '[()]'),
    normalized_name TEXT NOT NULL UNIQUE
);
INSERT INTO bot_labels (name, normalized_name)
SELECT min(label), lower(btrim(label)) FROM (
    SELECT unnest(receipt_labels) AS label FROM media_files
    UNION ALL SELECT unnest(receipt_labels) FROM text_receipts
    UNION ALL SELECT unnest(receipt_labels) FROM client_payments
) labels WHERE length(btrim(label)) BETWEEN 1 AND 80 AND label !~ '[()]'
GROUP BY lower(btrim(label)) ON CONFLICT (normalized_name) DO NOTHING;
