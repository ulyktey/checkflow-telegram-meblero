# Feature 4 — Evaluation

## Implementation status

Implemented persistent Telegram album grouping and per-message context, with each media file retained as its own document record. Album association stores the source text and message IDs as evidence, accepts a single unambiguous text label within the configured message/time window, and marks conflicting text or nearby competing albums for review. The authenticated recent-albums API and Inbox UI expose album membership, timestamps, captions, evidence, and each image record.

Standalone text is now able to resolve context even when Telegram delivers it in a later poll/page: ingestion revisits nearby albums when standalone text is persisted. Replayed messages continue to use stable message, album, and media keys.

## Acceptance evidence still required

- Apply migration `004_album_context.sql` after migrations 001–003.
- Verify same-grouped-ID messages display as one album and different grouped IDs remain separate.
- Verify each image can be reviewed and corrected independently.
- Verify caption text and standalone text both associate within five minutes and three message IDs, including when the standalone text arrives in a later poll.
- Verify multiple plausible labels and competing albums retain evidence and require review.
- Verify the authenticated recent-albums API and Inbox UI show source message IDs, timestamps, captions, album membership, and one media record per image.
- Replay overlapping Telegram pages and confirm album membership, evidence, and media records remain idempotent.

No PostgreSQL-backed or browser acceptance checks have been run for this feature in this workspace.
