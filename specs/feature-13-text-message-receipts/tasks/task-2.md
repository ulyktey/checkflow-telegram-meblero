# Task 2 — Detect expense messages

- Add a worker job path for unprocessed text-only Telegram messages.
- Use the configured model and a versioned strict output schema to classify expense versus ordinary text.
- Extract only the payable amount, currency, date, project label, and short supporting evidence.
- Retry recoverable provider errors without losing the source message.
