# Feature 3 — Evaluation

## Implementation status

Implemented: configurable 5–1440 minute scheduling (60 minute default), manual poll queue, PostgreSQL poll leases, 20-message cursor overlap, durable message/media rows, atomic private image downloads, SHA-256 metadata, queue job creation, and stale lease recovery.

## Evidence still required

- Apply migration `003_durable_ingestion.sql` after migrations 001 and 002.
- Verify initial backfill, scheduled and manual polls, interval changes, and selected-source-only reads against Telegram.
- Simulate media download failure and confirm the cursor remains unchanged; retry and confirm progress resumes.
- Verify two worker instances cannot advance the same poll concurrently.
- Restart the worker during download and after media/job commit; confirm no skipped messages, duplicate jobs, or public media access.
- Verify an image file is atomically stored with private permissions and matching SHA-256 in PostgreSQL.

Feature 3 is implemented but not marked complete until the evidence above is recorded.
