ALTER TABLE telegram_connection
    ADD COLUMN IF NOT EXISTS selected_peer_kind TEXT,
    ADD COLUMN IF NOT EXISTS selected_peer_id BIGINT,
    ADD COLUMN IF NOT EXISTS selected_access_hash BIGINT,
    ADD COLUMN IF NOT EXISTS last_message_id BIGINT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS poll_interval_minutes SMALLINT NOT NULL DEFAULT 60,
    ADD COLUMN IF NOT EXISTS poll_status TEXT NOT NULL DEFAULT 'idle',
    ADD COLUMN IF NOT EXISTS poll_requested_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS poll_lock_token UUID,
    ADD COLUMN IF NOT EXISTS poll_lock_expires_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS last_poll_started_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS last_successful_poll_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS next_poll_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS last_poll_error_code TEXT;

DO $$ BEGIN
    ALTER TABLE telegram_connection ADD CONSTRAINT ck_telegram_poll_interval
        CHECK (poll_interval_minutes BETWEEN 5 AND 1440);
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    ALTER TABLE telegram_connection ADD CONSTRAINT ck_telegram_poll_status
        CHECK (poll_status IN ('idle', 'queued', 'running', 'error'));
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS telegram_messages (
    id BIGSERIAL PRIMARY KEY,
    connection_id SMALLINT NOT NULL REFERENCES telegram_connection(id),
    chat_id TEXT NOT NULL,
    message_id BIGINT NOT NULL,
    grouped_id TEXT,
    sent_at TIMESTAMPTZ NOT NULL,
    text TEXT,
    sender_id TEXT,
    forward_metadata JSONB,
    download_state TEXT NOT NULL DEFAULT 'none'
        CHECK (download_state IN ('none', 'pending', 'downloaded', 'failed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (connection_id, chat_id, message_id)
);

CREATE INDEX IF NOT EXISTS ix_telegram_messages_chat_message
    ON telegram_messages (connection_id, chat_id, message_id DESC);

CREATE TABLE IF NOT EXISTS media_files (
    id BIGSERIAL PRIMARY KEY,
    telegram_message_id BIGINT NOT NULL REFERENCES telegram_messages(id) ON DELETE CASCADE,
    telegram_media_id TEXT NOT NULL,
    mime_type TEXT,
    size_bytes BIGINT,
    sha256 CHAR(64),
    storage_key TEXT NOT NULL,
    download_state TEXT NOT NULL DEFAULT 'pending'
        CHECK (download_state IN ('pending', 'downloaded', 'failed')),
    last_error_code TEXT,
    downloaded_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (telegram_message_id, telegram_media_id)
);

CREATE INDEX IF NOT EXISTS ix_media_files_download_state
    ON media_files (download_state, updated_at);

CREATE TABLE IF NOT EXISTS processing_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    media_file_id BIGINT NOT NULL REFERENCES media_files(id) ON DELETE CASCADE,
    job_type TEXT NOT NULL DEFAULT 'extract_receipt',
    schema_version TEXT NOT NULL DEFAULT '1',
    status TEXT NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'processing', 'retry_wait', 'completed', 'failed')),
    attempt_count SMALLINT NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_expires_at TIMESTAMPTZ,
    lease_token UUID,
    last_error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (media_file_id, job_type, schema_version)
);

ALTER TABLE processing_jobs ADD COLUMN IF NOT EXISTS lease_token UUID;

CREATE INDEX IF NOT EXISTS ix_processing_jobs_claim
    ON processing_jobs (status, available_at, created_at);
