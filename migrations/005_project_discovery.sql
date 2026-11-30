CREATE TABLE IF NOT EXISTS projects (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL CHECK (char_length(btrim(name)) BETWEEN 1 AND 120),
    normalized_name TEXT NOT NULL UNIQUE,
    created_from TEXT NOT NULL DEFAULT 'reviewer'
        CHECK (created_from IN ('reviewer', 'telegram_label')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS project_aliases (
    id BIGSERIAL PRIMARY KEY,
    project_id BIGINT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    alias TEXT NOT NULL CHECK (char_length(btrim(alias)) BETWEEN 1 AND 120),
    normalized_alias TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (project_id, normalized_alias)
);

ALTER TABLE media_files
    ADD COLUMN IF NOT EXISTS project_id BIGINT REFERENCES projects(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS project_assignment_source TEXT
        CHECK (project_assignment_source IS NULL OR project_assignment_source IN ('telegram_label', 'reviewer'));

CREATE INDEX IF NOT EXISTS ix_media_files_project
    ON media_files (project_id, created_at DESC);

CREATE TABLE IF NOT EXISTS project_label_events (
    id BIGSERIAL PRIMARY KEY,
    project_id BIGINT NOT NULL REFERENCES projects(id),
    album_id BIGINT NOT NULL REFERENCES telegram_albums(id),
    chat_id TEXT NOT NULL,
    source_message_id BIGINT,
    source_label TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('created', 'matched')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (album_id, project_id, source_label, outcome)
);
