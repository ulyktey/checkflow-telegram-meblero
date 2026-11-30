-- Remember intentionally purged source messages so poll overlap cannot download them again.
CREATE TABLE IF NOT EXISTS deleted_telegram_messages (
    connection_id SMALLINT NOT NULL REFERENCES telegram_connection(id),
    chat_id TEXT NOT NULL,
    message_id BIGINT NOT NULL,
    deleted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (connection_id, chat_id, message_id)
);
