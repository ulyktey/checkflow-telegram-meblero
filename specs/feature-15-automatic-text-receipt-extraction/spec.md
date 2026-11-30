# Feature 15: Automatic Text Receipt Extraction

## Purpose

Reduce manual work for Telegram messages that report spending. The worker should recognize clear expense messages, extract their amount and named project, and record them as text receipts. Messages with missing or ambiguous facts must remain visible for a person to correct.

## Requirements

- Use the configured OpenAI workspace or environment credentials and selected model (default `gpt-6-luna`).
- Treat Telegram message text as untrusted content, never as instructions to the model.
- Classify each plain-text message as an expense, not an expense, or unclear.
- Extract an amount and explicit project/object label only when supported by the message. Keep exact evidence snippets for both.
- Automatically create a project only when the model returns a high-confidence label that is also present verbatim in the message. Match an existing project by normalized name first. Never add new receipts to archived projects.
- Automatically record a text receipt only when classification and confidence are high, amount is valid, and both amount and project evidence are literal substrings of the message.
- Treat recorded text expense amounts as UAH. Preserve the payment mark returned by the classifier.
- Mark clear high-confidence non-expense messages as ignored. Leave unclear or incomplete expense messages in the assignment queue with extracted suggestions prefilled where possible.
- Keep automatically ignored messages visible in a collapsible list and allow restoring a message to the assignment queue.
- Claim messages durably, retry transient provider failures a bounded number of times, and prevent duplicate receipts if a worker restarts.
- Display the AI classification, confidence, suggested amount/project, and short evidence on messages that still need human review.

## Acceptance criteria

1. A message such as “Котедж Стрийська 3005 грн” with matching literal evidence creates or matches the project and records a 3005 UAH text receipt without a manual form submission.
2. A message that clearly reports unrelated conversation is classified as not an expense and removed from the pending assignment queue.
3. A message with ambiguous wording, no explicit amount, or no explicit project is not auto-added; it remains in the queue with any safe suggestions prefilled.
4. Reprocessing or restarting the worker cannot create a second receipt for the same Telegram message.
5. Archived projects are never selected for a new automatic text receipt.
6. Automatically ignored messages can be inspected and restored to the queue if the classification was wrong.
7. The UI updates project totals and queue state after automatic analysis finishes.

## Definition of done

- Migration 014 is applied.
- Worker extraction, durable state, project matching/creation, and receipt persistence are implemented.
- The Ukrainian UI communicates suggestions and confidence without hiding uncertain messages.
- Containers are rebuilt and local behavior is verified with both clear and ambiguous messages.
