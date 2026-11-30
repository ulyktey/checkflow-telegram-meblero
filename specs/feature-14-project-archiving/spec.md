# Feature 14 — Project Archiving

## Purpose
Let a reviewer close completed projects without deleting their receipt history or totals.

## Requirements
- Archive and restore a project from its expanded project card.
- Keep archived project records and assigned receipts in the database.
- Remove archived projects from active project totals and all selectors used to assign new receipts.
- Show archived projects in a separate collapsed list with a restore action.
- Do not automatically assign newly imported Telegram receipts to an archived project; leave those receipts unassigned for a reviewer.
- Reject API attempts to assign new receipts to archived projects.
- Preserve the ability to open prior receipts by restoring the project.

## Acceptance criteria
1. Archiving a project removes it from active project cards and selectors without deleting its receipts.
2. Restoring a project returns it to active project cards with its prior receipt history and totals.
3. Newly imported receipts matching an archived project label remain unassigned.
4. Direct assignment and review correction APIs reject archived project IDs with a clear error.
5. Archiving and restoring are auditable reviewer actions.

## Definition of done
Database migration, authenticated archive/restore API, assignment protection, inline project UI, archived project list, and acceptance evidence are complete.
