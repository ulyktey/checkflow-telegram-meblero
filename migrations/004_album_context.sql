CREATE TABLE IF NOT EXISTS telegram_albums (
    id BIGSERIAL PRIMARY KEY,
    connection_id SMALLINT NOT NULL REFERENCES telegram_connection(id),
    chat_id TEXT NOT NULL,
    album_key TEXT NOT NULL,
    telegram_grouped_id TEXT,
    label_candidate TEXT,
    label_source TEXT NOT NULL DEFAULT 'none'
        CHECK (label_source IN ('none', 'album_caption', 'adjacent_text')),
    association_status TEXT NOT NULL DEFAULT 'none'
        CHECK (association_status IN ('none', 'resolved', 'needs_review')),
    label_evidence JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (connection_id, chat_id, album_key)
);

ALTER TABLE telegram_messages
    ADD COLUMN IF NOT EXISTS album_id BIGINT REFERENCES telegram_albums(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS ix_telegram_albums_recent
    ON telegram_albums (connection_id, chat_id, updated_at DESC);

CREATE INDEX IF NOT EXISTS ix_telegram_messages_album
    ON telegram_messages (album_id, message_id);
