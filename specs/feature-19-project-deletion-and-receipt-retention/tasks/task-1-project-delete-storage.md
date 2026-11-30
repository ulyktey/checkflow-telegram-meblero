# Task 1 — Delete projects without deleting receipt evidence

- Add a delete endpoint and database operation for active and archived projects.
- Delete associated image/text receipt rows, extraction and review data, and project label history in the database.
- Capture image storage keys and remove those files from the named media volume.
- Remove source messages that are no longer referenced by any receipt; preserve any message still referenced by another receipt.
- Record minimal tombstones so Telegram's cursor overlap will not import those deleted messages again.
- Done when deleting a project removes its receipt records and original images, and returns counts, freed bytes, and any file-cleanup failures.
