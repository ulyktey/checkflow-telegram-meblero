# Feature 8 — Project Totals

## Purpose
Show trusted, explainable receipt counts and amounts for each project.

## Requirements
- Show per-project count and decimal total.
- Include confirmed text-message receipts with image receipts in project counts and totals.
- Separate confirmed paid, confirmed payment-unverified, needs review, possible duplicate, and rejected records.
- Only valid confirmed records with a resolved project contribute to confirmed totals; this includes audited automatic confirmations after high-confidence extraction.
- Recalculate from canonical receipt state after correction/confirmation; no floating-point money.
- Keep different currencies in separate totals; never add amounts across currencies.
- Filter summaries by receipt date and record status. When a receipt date is absent, use the source message date for date filtering.

## Acceptance criteria
1. Project summary matches the confirmed underlying receipt records.
2. Payment-unverified totals remain separate from confirmed-paid totals.
3. Pending, rejected, and unresolved duplicate records do not inflate confirmed expense totals.
4. A correction/confirmation changes a total exactly once.
5. Date and status filters return matching project summaries while keeping paid and payment-unverified amounts separate by currency.

## Definition of done
Summary queries/API/UI, decimal handling, filtering, and acceptance evidence are complete.
