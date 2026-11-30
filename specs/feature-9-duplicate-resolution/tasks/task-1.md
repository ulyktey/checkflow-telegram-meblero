# Task 1 — Enforce source identity and exact image identity

Use the existing Telegram message/media unique keys for replay idempotency. Add a SHA-256 canonical-image pointer and unique canonical hash index. When an identical image arrives, retain its media row and suppress its extraction job.

**Acceptance:** Replayed message/media identity produces no new source row, and byte-identical image media links to a canonical row without another extraction job.

**Definition of done:** Changes are reviewable, errors are handled, and evidence is recorded in the feature evaluation when verified.
