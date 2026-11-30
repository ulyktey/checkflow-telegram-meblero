# Feature 6 — Receipt Vision Extraction

## Purpose
Use vision to propose receipt fields while leaving uncertain values visible for human review.

## Requirements
- Send private receipt images to the configured OpenAI Responses API using strict versioned structured output.
- Propose document type/date, payable total/currency, printed project label, payment mark, and evidence text.
- Persist model/prompt provenance and safe raw structured output.
- Validate output types, dates, currency, and nonnegative decimal amount.
- When a high-confidence payable total has no currency in the source output, use UAH as the default and record that fallback.
- Distinguish payable total from subtotal, tax, tendered cash, and change.
- Never auto-confirm; missing/uncertain values remain null/unknown.
- Keep each extraction tied to its media SHA-256 and expose per-image processing state, attempts, and safe failure codes to reviewers.
- Preserve a proposed total only when the model classifies it as the payable total with high confidence and deterministic validation accepts it.

## Acceptance criteria
1. Valid image response persists as an unconfirmed candidate with provenance.
2. Unreadable/uncertain amount stays missing and visible to reviewers.
3. Subtotal/tax/tender/change is not accepted as payable total.
4. Provider timeout, refusal, invalid schema, or rate limit is recoverable and does not lose source media.
5. Reviewer UI shows queued/processing/retry/failed/extracted state, missing amount, uncertainty, and model/prompt provenance.

## Definition of done
Prompt/schema versioning, provider integration, deterministic validation, failure handling, and evidence are complete.
