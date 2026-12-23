-- Keep the historical project identifiers and merge evidence even after either
-- project is deleted. The history is a record, not ownership of live projects.
ALTER TABLE project_merge_history
    DROP CONSTRAINT IF EXISTS project_merge_history_source_project_id_fkey,
    DROP CONSTRAINT IF EXISTS project_merge_history_target_project_id_fkey;
