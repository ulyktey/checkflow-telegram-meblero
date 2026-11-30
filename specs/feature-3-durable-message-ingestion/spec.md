# Feature 3 — Durable Message Ingestion

## Purpose
Poll the selected Telegram source without skipping messages or processing the same message/media twice.

## Requirements
- Run on a saved configurable interval when enabled (5–1440 minutes; default 60) and support reviewer-triggered polling.
- Persist message metadata, captions, timestamps, source IDs, and media metadata in PostgreSQL.
- Use saved cursor plus bounded overlap, a single-poll lock, unique source keys, and cursor-after-commit behavior.
- Download media atomically to private persistent storage and compute SHA-256.
- Recover incomplete downloads and jobs after process restart; never advance past unpersisted source data.

## Acceptance criteria
1. Poll reads only the configured chat/channel and imports new source messages.
2. Replayed pages create no duplicate rows or jobs.
3. A failed DB write or media download does not advance the cursor or mark media complete.
4. Concurrent/manual and scheduled polls serialize safely.
5. Restart resumes work without losing the cursor or stored media.
6. A reviewer can change the polling interval in Settings; the worker uses the saved interval for the next scheduled poll.

## Definition of done
Schema, migration, poller, durable media writes, retry/restart behavior, and recorded acceptance evidence are complete.
