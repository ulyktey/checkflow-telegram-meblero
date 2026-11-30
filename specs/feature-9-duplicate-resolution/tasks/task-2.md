# Task 2 — Implement candidate similarity checks using available document/date/amount evidence

After a successful extraction, compare it with other extracted receipts. A possible match requires equal payable total, currency, and receipt date; conflicting known document types are excluded. Persist reasons and rule version.

**Acceptance:** The worker records deterministic, conservative match candidates and does not discard candidate images or extracted values.

**Definition of done:** Changes are reviewable, errors are handled, and evidence is recorded in the feature evaluation when verified.
