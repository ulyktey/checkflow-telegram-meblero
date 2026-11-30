# Feature 13 — Text Message Receipts

## Purpose
Treat Telegram text messages that report an expense as first-class receipts, so they can be assigned to a project and included in that project's UAH total just like image receipts.

## Requirements
- Detect expense-like text messages from the selected Telegram chat and process them through the worker; ordinary conversation messages must not become receipts.
- Use the configured OpenAI model (default `gpt-6-luna`) to extract a payable amount, currency, date when present, and project name when present.
- Default a high-confidence amount with no stated currency to UAH, following the image receipt rule; preserve the original message and extraction evidence.
- Store a text receipt as its own durable record keyed to its Telegram message, with extraction provenance and review state. Do not create a fake media/image record.
- Assign a text receipt to a clearly identified existing project or create a project when the message clearly names a new one. Do not guess when the project is ambiguous.
- Show unassigned text receipts alongside unassigned images in the project assignment queue. The reviewer can assign one to an existing project or create a project from the message.
- Put standalone text-only Telegram messages that are not automatically recognized as receipts into the same assignment queue for human triage.
- Let the reviewer add a queued message as a confirmed UAH receipt by entering its amount and selecting a project, or mark it as “not an expense” so it leaves the active queue.
- Let the reviewer permanently delete a queued message from the local workspace after an explicit confirmation.
- Preserve ignored source messages for audit/history; hide them from the active assignment queue and exclude them from receipt totals.
- Send missing or uncertain amounts to the human review queue; successfully extracted amounts with a resolved project are auto-confirmed and do not require review.
- Include confirmed text receipts in project receipt counts, numbered receipt lists, and UAH grand totals. Exclude rejected receipts and confirmed duplicates from totals.
- Let a reviewer open the source Telegram text, correct its amount/date/project, confirm or reject it, and retain an audit trail.
- Prevent duplicate text receipts when Telegram replays or updates an already ingested message.

## Acceptance criteria
1. A clear message such as “витратили 1 250 грн на котедж 2” is stored once, associated with “Котедж 2”, auto-confirmed, and counted in its UAH total.
2. A message with a clear amount but no currency uses UAH and records that default as extraction provenance.
3. A text-only message that is not automatically recognized appears in the assignment queue with its source text and Telegram date.
4. Reviewer can enter an amount, select a project, add the text as a confirmed UAH receipt, and see it counted once in the project total.
5. Reviewer can mark a queued message as “not an expense”; it leaves the active queue and never affects totals.
6. A message with no reliable amount or an ambiguous project remains in the queue and is excluded from confirmed totals until resolved.
7. Re-polling the same Telegram message does not create another queue item or double-count its receipt.
8. Text receipts and image receipts appear together in project counts and totals, while their source type remains clear in project detail.

## Definition of done
Text expense detection, durable extraction and review state, project resolution and manual assignment, review actions, duplicate protection, combined project summaries, Ukrainian UI, and acceptance evidence are complete.
