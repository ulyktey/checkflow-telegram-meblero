-- Remember explicitly deleted project names so old Telegram context cannot recreate them.
CREATE TABLE IF NOT EXISTS deleted_project_labels (
    normalized_name text PRIMARY KEY,
    deleted_at timestamptz NOT NULL DEFAULT now()
);
