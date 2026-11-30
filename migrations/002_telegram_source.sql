CREATE TABLE IF NOT EXISTS telegram_connection (
    id SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    api_id_encrypted BYTEA,
    api_hash_encrypted BYTEA,
    session_encrypted BYTEA,
    phone_hint TEXT,
    connection_state TEXT NOT NULL DEFAULT 'disconnected'
        CHECK (connection_state IN ('connected', 'disconnected', 'reauth_required')),
    selected_chat_id TEXT,
    selected_chat_title TEXT,
    selected_chat_type TEXT,
    polling_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS telegram_login_challenges (
    id UUID PRIMARY KEY,
    created_by_subject TEXT NOT NULL,
    created_by_email TEXT NOT NULL,
    api_id_encrypted BYTEA NOT NULL,
    api_hash_encrypted BYTEA NOT NULL,
    session_encrypted BYTEA NOT NULL,
    phone_code_hash_encrypted BYTEA NOT NULL,
    phone_hint TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('code_required', 'password_required', 'expired')),
    attempts SMALLINT NOT NULL DEFAULT 0,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_telegram_login_challenges_expires_at
    ON telegram_login_challenges (expires_at);
