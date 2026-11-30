# Task 4 — Extract and confirm text receipt amounts

- Validate model output deterministically and reject malformed or non-payable amounts.
- Apply UAH only to a high-confidence payable amount with no explicit currency.
- Auto-confirm when amount and project are resolved; leave uncertain or incomplete candidates for review.
- Preserve extraction provenance and before/after audit events.
