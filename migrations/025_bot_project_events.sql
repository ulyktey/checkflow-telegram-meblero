CREATE TABLE IF NOT EXISTS bot_project_events (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL,
    project_id BIGINT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('archive', 'restore')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
