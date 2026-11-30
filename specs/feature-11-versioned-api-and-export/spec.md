# Feature 11 — Versioned API and Export

## Purpose
Provide a stable, authenticated JSON contract for the React UI and future consumers.

## Requirements
- Version routes under `/api/v1` and include schema version in exported/contract payloads.
- Provide settings/source, poll status, projects/aliases, receipt list/detail/image, correction/actions, summaries, and JSON export.
- Validate inputs and state transitions; use `limit`/`offset` pagination for large receipt, album, extraction, and unassigned lists; filter the review queue and export by status/search/project/date.
- Return consistent error codes and never expose credentials, raw session keys, or filesystem paths.
- Enforce Access JWT and CSRF requirements from Feature 1.
- Export the effective reviewer-corrected receipt fields, status, project, and source context in a downloadable versioned JSON document; include page metadata for large exports.

## Acceptance criteria
1. React can complete all in-scope workflows using documented endpoints.
2. Export reflects reviewer corrections and confirmed state.
3. Unauthorized, invalid, and validation-failed requests return documented error objects.
4. Export contains no secrets or local paths.

## Definition of done
Endpoint schemas, authorization, pagination, error contract, export versioning, and evidence are complete.
