-- Store each monitored dialog and its independent polling cursor/configuration.
CREATE TABLE IF NOT EXISTS telegram_sources (
    id BIGSERIAL PRIMARY KEY,
    connection_id SMALLINT NOT NULL REFERENCES telegram_connection(id) ON DELETE CASCADE,
    chat_id TEXT NOT NULL,
    title TEXT NOT NULL,
    chat_type TEXT NOT NULL,
    peer_kind TEXT,
    peer_id BIGINT,
    access_hash BIGINT,
    polling_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    poll_interval_minutes SMALLINT NOT NULL DEFAULT 60 CHECK (poll_interval_minutes BETWEEN 5 AND 1440),
    last_message_id BIGINT NOT NULL DEFAULT 0,
    poll_status TEXT NOT NULL DEFAULT 'idle' CHECK (poll_status IN ('idle', 'queued', 'running', 'error')),
    poll_requested_at TIMESTAMPTZ,
    poll_lock_token UUID,
    poll_lock_expires_at TIMESTAMPTZ,
    last_poll_started_at TIMESTAMPTZ,
    last_successful_poll_at TIMESTAMPTZ,
    next_poll_at TIMESTAMPTZ,
    last_poll_error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (connection_id, chat_id)
);

CREATE INDEX IF NOT EXISTS ix_telegram_sources_due_poll
    ON telegram_sources (next_poll_at, poll_requested_at)
    WHERE polling_enabled OR poll_requested_at IS NOT NULL;

-- Preserve the previously selected source and its polling cursor/configuration.
INSERT INTO telegram_sources (
    connection_id, chat_id, title, chat_type, peer_kind, peer_id, access_hash,
    polling_enabled, poll_interval_minutes, last_message_id, poll_status,
    poll_requested_at, poll_lock_token, poll_lock_expires_at,
    last_poll_started_at, last_successful_poll_at, next_poll_at, last_poll_error_code
)
SELECT id, selected_chat_id, COALESCE(selected_chat_title, selected_chat_id),
       COALESCE(selected_chat_type, 'group'), selected_peer_kind, selected_peer_id,
       selected_access_hash, polling_enabled, poll_interval_minutes, last_message_id,
       poll_status, poll_requested_at, poll_lock_token, poll_lock_expires_at,
       last_poll_started_at, last_successful_poll_at, next_poll_at, last_poll_error_code
FROM telegram_connection
WHERE id = 1 AND selected_chat_id IS NOT NULL
ON CONFLICT (connection_id, chat_id) DO NOTHING;

-- The account row now holds only the shared Telegram credentials/session.
UPDATE telegram_connection
SET selected_chat_id = NULL, selected_chat_title = NULL, selected_chat_type = NULL,
    selected_peer_kind = NULL, selected_peer_id = NULL, selected_access_hash = NULL,
    polling_enabled = FALSE, poll_requested_at = NULL, poll_lock_token = NULL,
    poll_lock_expires_at = NULL, poll_status = 'idle', next_poll_at = NULL
WHERE id = 1;
