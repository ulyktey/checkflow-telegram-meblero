CREATE TABLE IF NOT EXISTS bot_project_labels (
    project_id BIGINT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    label_id BIGINT NOT NULL REFERENCES bot_labels(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (project_id, label_id)
);

-- Match the effective project and the same label sources used in project receipts.
CREATE OR REPLACE VIEW bot_historical_project_labels AS
WITH history AS (
    SELECT COALESCE(review.project_id, media.project_id) AS project_id,
           media.receipt_labels AS stored_labels,
           concat_ws(' ', message.text, album.label_candidate, project.name) AS label_context
    FROM media_files media
    JOIN telegram_messages message ON message.id = media.telegram_message_id
    LEFT JOIN receipt_reviews review ON review.media_file_id = media.id
    LEFT JOIN telegram_albums album ON album.id = message.album_id
    JOIN projects project ON project.id = COALESCE(review.project_id, media.project_id)
    UNION ALL
    SELECT receipt.project_id, receipt.receipt_labels, concat_ws(' ', message.text, project.name)
    FROM text_receipts receipt
    JOIN telegram_messages message ON message.id = receipt.telegram_message_row_id
    JOIN projects project ON project.id = receipt.project_id
    UNION ALL
    SELECT payment.project_id, payment.receipt_labels, concat_ws(' ', message.text, project.name)
    FROM client_payments payment
    JOIN telegram_messages message ON message.id = payment.telegram_message_row_id
    JOIN projects project ON project.id = payment.project_id
)
SELECT DISTINCT history.project_id, btrim(label) AS name, lower(btrim(label)) AS normalized_name
FROM history
CROSS JOIN LATERAL unnest(
    COALESCE(history.stored_labels, '{}'::TEXT[]) ||
    ARRAY(SELECT found[1] FROM regexp_matches(history.label_context, '\(([^()]*)\)', 'g') AS found)
) AS labels(label)
WHERE char_length(btrim(label)) BETWEEN 1 AND 80
  AND label !~ '[()]' AND label !~ E'[\n\r]';

INSERT INTO bot_labels (name, normalized_name)
SELECT min(name), normalized_name FROM bot_historical_project_labels GROUP BY normalized_name
ON CONFLICT (normalized_name) DO NOTHING;

INSERT INTO bot_project_labels (project_id, label_id)
SELECT DISTINCT history.project_id, label.id
FROM bot_historical_project_labels history
JOIN bot_labels label ON label.normalized_name = history.normalized_name
ON CONFLICT (project_id, label_id) DO NOTHING;
