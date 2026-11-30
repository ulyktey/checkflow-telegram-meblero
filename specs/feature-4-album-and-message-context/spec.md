# Feature 4 — Album and Message Context

## Purpose
Keep each Telegram photo album together while preserving each image as its own receipt candidate and retaining source context.

## Requirements
- Group messages with the same Telegram `grouped_id` into an album.
- Treat each image as a separate document candidate.
- Preserve caption/text, message ID, timestamp, and album membership for review.
- Consider standalone text within five minutes and three message IDs of an album only when exactly one label is plausible and no competing album/label intervenes.
- Preserve ambiguity instead of silently assigning a label.
- Expose recent grouped messages and per-image media records through an authenticated API and the UI.
- Preserve original Telegram context as evidence; this feature does not create projects or assign receipts to projects.

## Acceptance criteria
1. Same-grouped-ID messages display as one album; different albums remain distinct.
2. Every image can be reviewed/corrected independently.
3. Unambiguous nearby text is associated with the album.
4. Conflicting or multiple plausible labels require review.
5. The recent albums view displays grouped messages and each image as a separate document record.
6. Album details retain source message IDs, timestamps, captions, and the evidence behind a resolved or ambiguous text association.

## Definition of done
Association rules, persisted source context, review representation, and acceptance evidence are complete.
