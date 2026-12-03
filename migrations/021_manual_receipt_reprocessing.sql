ALTER TABLE receipt_review_events
    DROP CONSTRAINT IF EXISTS receipt_review_events_action_check;

ALTER TABLE receipt_review_events
    ADD CONSTRAINT receipt_review_events_action_check CHECK (
        action IN ('correction_saved', 'confirmed', 'rejected', 'marked_possible_duplicate',
                   'duplicate_resolved', 'auto_confirmed', 'reprocessing_requested')
    );
