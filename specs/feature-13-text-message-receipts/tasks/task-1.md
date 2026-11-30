# Task 1 — Define text receipt data model

- Add a durable text-receipt record keyed by Telegram message identity.
- Store source text, extraction candidate, UAH fallback provenance, project association, status, and timestamps.
- Keep text receipts separate from media files while exposing a common receipt shape to project and review queries.
- Add migration and indexes that support idempotent ingestion and queue lookup.
