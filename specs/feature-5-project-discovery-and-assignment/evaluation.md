# Feature 5 — Evaluation

## Implementation status

Implemented canonical project and alias persistence, case/whitespace-normalized exact matching, safe project auto-creation from resolved Telegram text, label provenance, per-image manual assignment, an unassigned review queue, reviewer project/alias controls, and request auditing through the authenticated API boundary. Ambiguous labels and model/OCR output do not auto-create or assign projects.

Python source files passed AST syntax parsing. The test suite, PostgreSQL migration, and live UI/API flows have not been run.

## Evidence still required

- Apply migration `005_project_discovery.sql` after migrations 001–004.
- Verify canonical-name and alias matching with case and whitespace variations.
- Verify a new resolved Telegram label creates exactly one project and records the source message and creation outcome across poll replay.
- Verify conflicting/oversized labels remain unassigned and image-only labels do not create projects.
- Verify canonical and alias collisions are rejected without merging distinct project names.
- Verify reviewers can create/rename projects, add/remove aliases, and assign/reassign individual images; confirm the API audit log records each mutation.
- Verify reviewer assignments survive Telegram poll overlap/replay.

Feature 5 is implemented but not marked complete until the evidence above is recorded.
