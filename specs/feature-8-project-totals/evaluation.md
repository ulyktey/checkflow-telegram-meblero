# Feature 8 — Evaluation

## Implementation status

Implemented project list summaries and project detail summary endpoints derived from `receipt_reviews` plus current project assignments. Paid and payment-unverified totals are exact PostgreSQL `NUMERIC` sums returned as decimal strings and are grouped by currency. Pending/invalid confirmed records, possible duplicates, resolved duplicates, and rejected records have separate counts and never contribute to expense totals. Date and status filters are available in the API and project summary UI.

Python source files passed AST syntax parsing and Docker Compose configuration validation. No database-backed aggregation checks or browser UI flow were run.

## Evidence still required

- Verify each project's totals against canonical confirmed receipt rows, including multiple receipts in one currency and across currencies.
- Verify paid and payment-unverified amounts remain separate and no cross-currency sum is produced.
- Verify pending, invalid, duplicate, possible-duplicate, and rejected states do not inflate totals.
- Verify date and status filters, including source-message date fallback when receipt date is missing.
- Correct and reconfirm a receipt; verify the canonical total changes once and is unchanged by repeated summary reads.

Feature 8 is implemented but not marked complete until the evidence above is recorded.
