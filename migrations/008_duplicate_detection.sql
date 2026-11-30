ALTER TABLE media_files
    ADD COLUMN IF NOT EXISTS exact_duplicate_of_media_id BIGINT REFERENCES media_files(id);

DO $$ BEGIN
    ALTER TABLE media_files
        ADD CONSTRAINT ck_media_exact_duplicate_not_self
        CHECK (exact_duplicate_of_media_id IS NULL OR exact_duplicate_of_media_id <> id);
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

WITH duplicate_hashes AS (
    SELECT sha256, MIN(id) AS canonical_media_id
    FROM media_files
    WHERE sha256 IS NOT NULL
    GROUP BY sha256
    HAVING COUNT(*) > 1
)
UPDATE media_files media
SET exact_duplicate_of_media_id = duplicate_hashes.canonical_media_id
FROM duplicate_hashes
WHERE media.sha256 = duplicate_hashes.sha256
  AND media.id <> duplicate_hashes.canonical_media_id
  AND media.exact_duplicate_of_media_id IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS ux_media_files_canonical_sha256
    ON media_files (sha256)
    WHERE sha256 IS NOT NULL AND exact_duplicate_of_media_id IS NULL;

CREATE TABLE IF NOT EXISTS receipt_duplicate_matches (
    id BIGSERIAL PRIMARY KEY,
    candidate_media_id BIGINT NOT NULL REFERENCES media_files(id) ON DELETE CASCADE,
    matched_media_id BIGINT NOT NULL REFERENCES media_files(id) ON DELETE CASCADE,
    similarity_score NUMERIC(4, 3) NOT NULL CHECK (similarity_score BETWEEN 0 AND 1),
    match_reasons JSONB NOT NULL,
    rule_version TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'possible'
        CHECK (status IN ('possible', 'duplicate', 'not_duplicate')),
    resolved_by_subject TEXT,
    resolved_by_email TEXT,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (candidate_media_id <> matched_media_id),
    UNIQUE (candidate_media_id, matched_media_id, rule_version)
);

CREATE INDEX IF NOT EXISTS ix_receipt_duplicate_matches_pending_candidate
    ON receipt_duplicate_matches (candidate_media_id, created_at DESC) WHERE status = 'possible';

CREATE INDEX IF NOT EXISTS ix_receipt_duplicate_matches_pending_match
    ON receipt_duplicate_matches (matched_media_id, created_at DESC) WHERE status = 'possible';
