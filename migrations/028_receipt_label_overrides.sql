-- NULL keeps labels derived from Telegram; an array is the reviewer’s complete per-receipt selection.
ALTER TABLE media_files ADD COLUMN IF NOT EXISTS receipt_labels_override TEXT[];
ALTER TABLE text_receipts ADD COLUMN IF NOT EXISTS receipt_labels_override TEXT[];
ALTER TABLE client_payments ADD COLUMN IF NOT EXISTS receipt_labels_override TEXT[];

CREATE OR REPLACE VIEW bot_historical_project_labels AS
WITH history AS (
    SELECT COALESCE(review.project_id, media.project_id) AS project_id,
           media.receipt_labels AS stored_labels, media.receipt_labels_override AS override_labels,
           concat_ws(' ', message.text, album.label_candidate, project.name) AS label_context
    FROM media_files media
    JOIN telegram_messages message ON message.id = media.telegram_message_id
    LEFT JOIN receipt_reviews review ON review.media_file_id = media.id
    LEFT JOIN telegram_albums album ON album.id = message.album_id
    JOIN projects project ON project.id = COALESCE(review.project_id, media.project_id)
    UNION ALL
    SELECT receipt.project_id, receipt.receipt_labels, receipt.receipt_labels_override, concat_ws(' ', message.text, project.name)
    FROM text_receipts receipt
    JOIN telegram_messages message ON message.id = receipt.telegram_message_row_id
    JOIN projects project ON project.id = receipt.project_id
    UNION ALL
    SELECT payment.project_id, payment.receipt_labels, payment.receipt_labels_override, concat_ws(' ', message.text, project.name)
    FROM client_payments payment
    JOIN telegram_messages message ON message.id = payment.telegram_message_row_id
    JOIN projects project ON project.id = payment.project_id
)
SELECT DISTINCT history.project_id, btrim(label) AS name, lower(btrim(label)) AS normalized_name
FROM history
CROSS JOIN LATERAL unnest(
    COALESCE(history.override_labels, COALESCE(history.stored_labels, '{}'::TEXT[]) ||
    ARRAY(SELECT found[1] FROM regexp_matches(history.label_context, '\(([^()]*)\)', 'g') AS found))
) AS labels(label)
WHERE char_length(btrim(label)) BETWEEN 1 AND 80
  AND label !~ '[()]' AND label !~ E'[\n\r]';

