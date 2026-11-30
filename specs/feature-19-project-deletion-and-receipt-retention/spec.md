# Feature 19 — Project Deletion and Receipt Retention

## Purpose
Allow reviewers to permanently remove obsolete projects and all their associated receipt data, including image files, to recover storage. Document where receipt files live and how their disk usage behaves.

## Requirements
- Keep archive and restore as reversible actions.
- Add a clearly labeled delete action for active and archived projects, with a confirmation naming the project and explaining that the action permanently removes its receipt data and image files.
- Delete the project, aliases, associated image and text receipt records, their extraction and review data, and project label history.
- Remove original image files for receipts belonging to the deleted project from the media volume.
- Delete the imported source message only when it has no remaining image or text receipt attached to another project.
- Keep a minimal source-message tombstone so Telegram polling overlap cannot re-download deliberately deleted receipts.
- Explain that originals are stored in the persistent `receipt_inbox_media` Docker volume, while metadata and parsed fields are stored in PostgreSQL.
- Avoid adding silent age-based deletion or compression that could remove evidence needed for review.

## Acceptance criteria
1. A reviewer can delete an active or archived project after a project-specific confirmation.
2. Associated receipt records, parsed fields, review history, and image files are removed when deletion completes.
3. Source Telegram messages used only by the deleted project's receipts are removed; messages still referenced by another receipt are retained.
4. The response reports how many image/text receipts, image files, and bytes were removed, and exposes file-cleanup failures.
5. Polling over a tombstoned Telegram message does not recreate the source message or download its media again.
6. Deleting a project that no longer exists returns a clear not-found response.
7. Documentation explains the media volume and that deleting a project frees the volume space used by its image receipts.

## Definition of done
Authenticated delete API, receipt and file cleanup, explicit confirmation, storage documentation, and build evidence are complete.
