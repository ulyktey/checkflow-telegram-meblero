# Feature 9 evaluation

## Implemented

- Telegram message and media replay identity continues to use the unique source keys from migration 003.
- Migration 008 adds a canonical SHA-256 image pointer, duplicate hash protection, and persistent fuzzy-match records.
- The ingestion worker serializes same-hash writes, retains exact duplicate media rows, and skips a second extraction job.
- Extraction records conservative possible matches when payable total, currency, and receipt date match and known document types do not conflict.
- The review queue and detail UI show exact duplicate links and possible-match evidence. Review decisions update pair state and create attributed audit events.
- Project summary classification places both sides of pending matches in `possible_duplicate`, so neither contributes to confirmed totals. Resolved duplicate images remain counted separately.

## Static checks

- `git diff --check` completed without whitespace errors.
- Python AST parsing passed for all 25 Python files.
- `docker compose --env-file .env.example config --quiet` passed.
- `git diff --check` passed.

## Integration acceptance still required

The repository has no connected PostgreSQL instance or browser session available in this task, so database migration application and end-to-end behavior have not been exercised. Confirm these scenarios in the running stack:

1. Replay a Telegram message and verify the existing source rows are reused.
2. Import a different Telegram image with identical bytes and verify the image row points to the canonical image and has no extraction job.
3. Extract two distinct images with matching date, currency, and payable total; verify both appear as possible duplicates and are omitted from confirmed project totals.
4. Resolve the pair as duplicate and as not duplicate; verify audit attribution and resulting project totals.
