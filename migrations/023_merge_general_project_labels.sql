-- Preserve labels from historical project names before moving their records.
ALTER TABLE media_files ADD COLUMN IF NOT EXISTS receipt_labels TEXT[] NOT NULL DEFAULT '{}';
ALTER TABLE text_receipts ADD COLUMN IF NOT EXISTS receipt_labels TEXT[] NOT NULL DEFAULT '{}';
ALTER TABLE client_payments ADD COLUMN IF NOT EXISTS receipt_labels TEXT[] NOT NULL DEFAULT '{}';

CREATE TABLE IF NOT EXISTS project_merge_history (
    source_project_id BIGINT PRIMARY KEY REFERENCES projects(id),
    target_project_id BIGINT NOT NULL REFERENCES projects(id),
    source_name TEXT NOT NULL,
    labels TEXT[] NOT NULL,
    merged_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Keep ingestion and manual reassignment from changing the affected rows mid-merge.
LOCK TABLE projects, media_files, receipt_reviews, text_receipts, client_payments IN SHARE ROW EXCLUSIVE MODE;

-- Only merge exact variants of «Загальні» followed by parenthesized labels.
CREATE TEMP TABLE general_project_merge ON COMMIT DROP AS
SELECT p.id AS source_id, p.name AS source_name,
       ARRAY(SELECT btrim(m[1]) FROM regexp_matches(p.name, '\(([^()]*)\)', 'g') m
             WHERE btrim(m[1]) <> '') AS labels
FROM projects p
WHERE lower(btrim(p.name)) ~ '^загальні[[:space:]]*(\([^()]+\)[[:space:]]*)+$';

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM general_project_merge) AND NOT EXISTS (
        SELECT 1 FROM projects WHERE normalized_name = 'загальні' AND NOT is_archived
    ) THEN
        RAISE EXCEPTION 'Cannot merge general projects: active base project Загальні was not found';
    END IF;
END $$;

INSERT INTO project_merge_history (source_project_id, target_project_id, source_name, labels)
SELECT m.source_id, target.id, m.source_name, m.labels
FROM general_project_merge m JOIN projects target ON target.normalized_name = 'загальні'
ON CONFLICT (source_project_id) DO NOTHING;

-- Reviews override media assignments, so label images using the effective project.
UPDATE media_files media SET receipt_labels = media.receipt_labels || m.labels
FROM general_project_merge m
WHERE COALESCE((SELECT r.project_id FROM receipt_reviews r WHERE r.media_file_id = media.id), media.project_id) = m.source_id;
UPDATE text_receipts receipt SET receipt_labels = receipt.receipt_labels || m.labels
FROM general_project_merge m WHERE receipt.project_id = m.source_id;
UPDATE client_payments payment SET receipt_labels = payment.receipt_labels || m.labels
FROM general_project_merge m WHERE payment.project_id = m.source_id;

UPDATE media_files media SET project_id = target.id
FROM general_project_merge m, projects target
WHERE media.project_id = m.source_id AND target.normalized_name = 'загальні';
UPDATE receipt_reviews review SET project_id = target.id
FROM general_project_merge m, projects target
WHERE review.project_id = m.source_id AND target.normalized_name = 'загальні';
UPDATE text_receipts receipt SET project_id = target.id
FROM general_project_merge m, projects target
WHERE receipt.project_id = m.source_id AND target.normalized_name = 'загальні';
UPDATE client_payments payment SET project_id = target.id
FROM general_project_merge m, projects target
WHERE payment.project_id = m.source_id AND target.normalized_name = 'загальні';

-- Keep IDs, aliases, label events and immutable review history intact.
UPDATE projects p SET is_archived = TRUE, archived_at = COALESCE(p.archived_at, now()), updated_at = now()
FROM general_project_merge m WHERE p.id = m.source_id;
