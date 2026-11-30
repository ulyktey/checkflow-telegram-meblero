CREATE TABLE IF NOT EXISTS provider_settings (
    id SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    openai_api_key_encrypted BYTEA,
    openai_model TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
