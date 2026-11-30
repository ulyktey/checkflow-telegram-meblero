# Task 1: Add Telegram source schema

- Add `telegram_sources` with per-source peer data, cursor, polling configuration, scheduling, status, and lease fields.
- Migrate the legacy selected chat and its state without changing imported message rows.
- Keep account credentials/session on `telegram_connection`.
- Verify existing and fresh database migration paths.
