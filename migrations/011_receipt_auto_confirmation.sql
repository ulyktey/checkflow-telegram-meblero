ALTER TABLE receipt_reviews
    ADD COLUMN IF NOT EXISTS confirmation_source TEXT NOT NULL DEFAULT 'reviewer';

ALTER TABLE receipt_reviews
    DROP CONSTRAINT IF EXISTS ck_receipt_review_confirmation_source;
ALTER TABLE receipt_reviews
    ADD CONSTRAINT ck_receipt_review_confirmation_source
    CHECK (confirmation_source IN ('reviewer', 'automatic_extraction'));

ALTER TABLE receipt_review_events
    DROP CONSTRAINT IF EXISTS receipt_review_events_action_check;
ALTER TABLE receipt_review_events
    ADD CONSTRAINT receipt_review_events_action_check
    CHECK (action IN ('correction_saved', 'confirmed', 'rejected', 'marked_possible_duplicate',
                      'duplicate_resolved', 'auto_confirmed'));

WITH candidates AS (
    SELECT media.id AS media_id, extraction.document_type, extraction.receipt_date,
           extraction.payable_total, 'UAH'::CHAR(3) AS currency,
           extraction.payment_mark, media.project_id
    FROM media_files media
    JOIN LATERAL (
        SELECT candidate.* FROM receipt_extractions candidate
        WHERE candidate.media_file_id = media.id
        ORDER BY candidate.created_at DESC LIMIT 1
    ) extraction ON true
    WHERE extraction.payable_total IS NOT NULL
      AND extraction.currency IS NULL
      AND (extraction.raw_output->>'currency' IS NULL OR btrim(extraction.raw_output->>'currency') = '')
      AND media.project_id IS NOT NULL
      AND media.exact_duplicate_of_media_id IS NULL
      AND NOT EXISTS (SELECT 1 FROM receipt_reviews review WHERE review.media_file_id = media.id)
      AND NOT EXISTS (
          SELECT 1 FROM receipt_duplicate_matches match
          WHERE match.status = 'possible'
            AND media.id IN (match.candidate_media_id, match.matched_media_id)
      )
), inserted AS (
    INSERT INTO receipt_reviews
        (media_file_id, status, document_type, receipt_date, payable_total, currency,
         payment_mark, project_id, confirmed_at, updated_by_subject, updated_by_email,
         confirmation_source)
    SELECT media_id, 'confirmed', document_type, receipt_date, payable_total, currency,
           payment_mark, project_id, now(), 'system:extraction',
           'automatic@receipt-inbox.local', 'automatic_extraction'
    FROM candidates
    ON CONFLICT (media_file_id) DO NOTHING
    RETURNING media_file_id, document_type, receipt_date, payable_total, currency, payment_mark, project_id
)
INSERT INTO receipt_review_events
    (media_file_id, reviewer_subject, reviewer_email, action, before_state, after_state)
SELECT media_file_id, 'system:extraction', 'automatic@receipt-inbox.local', 'auto_confirmed',
       jsonb_build_object('status', 'pending'),
       jsonb_build_object('status', 'confirmed', 'document_type', document_type,
                          'receipt_date', receipt_date, 'payable_total', payable_total,
                          'currency', currency, 'payment_mark', payment_mark,
                          'project_id', project_id, 'confirmation_source', 'automatic_extraction')
FROM inserted;
