# Feature 5 — Project Discovery and Assignment

## Purpose
Organize receipt candidates under canonical projects and create projects from clear project names posted in Telegram.

## Requirements
- Match clear caption/nearby chat labels to canonical project names after whitespace/case normalization.
- If a clear chat-text label has no match, automatically create a project from that label and record the source message.
- Do not auto-create or assign from handwriting/model output alone.
- Route conflicting/ambiguous labels to an unassigned review queue.
- Allow reviewers to create projects and assign/reassign receipts.
- Do not offer project aliases or fuzzy-merge distinct names.
- Keep assignment at the individual image level so images from one Telegram album can be corrected independently.
- Record the source chat, message ID, original label, and whether discovery created or matched a project.

## Acceptance criteria
1. An exact normalized project name resolves to the existing project.
2. An unambiguous new chat label creates a project and preserves its provenance.
3. Ambiguous or image-only labels do not silently create or assign a project.
4. Reviewer project edits and assignments are audited.
5. Reviewer can view projects and assign unassigned images one at a time; duplicate project names return a clear error.

## Definition of done
Project schema, matching and auto-creation rules, review actions, and acceptance evidence are complete.
