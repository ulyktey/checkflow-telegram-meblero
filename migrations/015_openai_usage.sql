CREATE TABLE IF NOT EXISTS openai_usage_events (
    id BIGSERIAL PRIMARY KEY,
    model TEXT NOT NULL,
    operation TEXT NOT NULL CHECK (operation IN ('receipt_image', 'telegram_text')),
    input_tokens BIGINT NOT NULL DEFAULT 0 CHECK (input_tokens >= 0),
    cached_input_tokens BIGINT NOT NULL DEFAULT 0 CHECK (cached_input_tokens >= 0),
    output_tokens BIGINT NOT NULL DEFAULT 0 CHECK (output_tokens >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_openai_usage_created_model ON openai_usage_events (created_at, model);
