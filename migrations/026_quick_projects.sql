-- Preserve existing project history and statuses when the names are already present.
INSERT INTO projects (name, normalized_name, created_from)
VALUES ('Загальні', 'загальні', 'reviewer'), ('Офіс', 'офіс', 'reviewer')
ON CONFLICT (normalized_name) DO NOTHING;
