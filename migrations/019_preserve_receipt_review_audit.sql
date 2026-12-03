-- Keep immutable review history after the associated receipt image is deleted.
-- media_file_id remains the historical identifier; it is intentionally not an FK.
ALTER TABLE receipt_review_events
    DROP CONSTRAINT IF EXISTS receipt_review_events_media_file_id_fkey;

COMMENT ON COLUMN receipt_review_events.media_file_id IS
    'Historical media_files.id; no foreign key so append-only audit events survive receipt deletion.';
