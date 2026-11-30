# Feature 9 — Duplicate Detection and Resolution

## Purpose
Avoid extracting identical image bytes more than once, and surface conservative likely matches for a human to decide. Receipt images and source messages remain available for audit.

## Requirements
- Telegram source identity is `(connection, chat, message)` and Telegram media identity is unique within its message. Replays reuse the existing source rows.
- SHA-256 identifies byte-for-byte image matches. Keep every Telegram media row, point duplicate media to the first canonical image, and do not enqueue another extraction job for the duplicate.
- On extraction, create a possible match only when payable total, currency, and receipt date all match another image. Exclude comparisons with conflicting known document types and exact SHA-256 matches. Record the reasons and rule version.
- Keep both sides of an unresolved possible match visible in the review queue and place them in a separate possible-duplicate summary category. They must not contribute to confirmed totals while the match is unresolved.
- Show candidate details and evidence to reviewers. A reviewer can resolve a selected pair as a duplicate or clear that pair as not a duplicate. The API records reviewer identity and a before/after event.
- A confirmed duplicate is retained, linked to its canonical receipt, and excluded from totals. Clearing a match restores the receipt's underlying review state; it does not erase extraction or source records.

## Acceptance criteria
1. A replayed Telegram message/image creates no duplicate candidate.
2. Two extracted images with the same date, currency, and payable total, and no conflicting known document type, are visible as a possible pair with evidence.
3. A reviewer can resolve the selected pair as duplicate or not duplicate, and the decision is recorded in the audit history with reviewer attribution.
4. Both sides of an unresolved pair are excluded from confirmed totals and counted as possible duplicates; after resolution the totals reflect the reviewer decision.
5. A byte-identical image remains visible and points to its canonical image, but receives no second extraction job.

## Definition of done
Schema migration, exact and fuzzy candidate checks, review API/UI resolution, totals behavior, and evaluation evidence are complete. Runtime verification requires a migrated PostgreSQL database and a browser session; these are not claimed by static checks.
