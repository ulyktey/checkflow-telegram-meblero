# Feature 7 — Evaluation

## Implementation status

Implemented an authenticated image/detail API, per-image review queue, manual field correction, save/confirm/reject actions, possible-duplicate and duplicate-resolution states, and reviewer-visible before/after history. Original model extractions remain unchanged. Confirmation requires a nonnegative payable total, supported currency, and project assignment. Receipt review events are append-only in PostgreSQL.

High-confidence payable totals with a resolved project are automatically confirmed when extraction completes. Missing currency defaults to UAH and is recorded in the review event; possible duplicates and missing totals remain actionable review items.

Python source files passed AST syntax parsing and Docker Compose configuration validation. The UI dependencies are not installed in this workspace, so no UI build, test suite, database migration, or browser flow was run.

## Evidence still required

- Apply migration `007_manual_receipt_review.sql` after migrations 001–006.
- Verify missing-total discovery, manual amount/currency entry, save, and confirmation with a project assigned.
- Verify confirmation rejects missing/invalid total, currency, or project.
- Verify date, document type, payment mark, and project corrections retain the original model output and append before/after history.
- Verify reject, possible-duplicate, duplicate, and not-duplicate states, including duplicate target validation.
- Verify image endpoint requires Access identity, serves only the private stored image, and sends no-store headers.
- Verify a rejected/duplicate receipt is excluded from confirmed totals when Feature 8 is implemented.

Feature 7 is implemented but not marked complete until the evidence above is recorded.
