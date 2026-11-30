# Feature 16: Project Review and Assignment Layout

## Purpose

Make it practical to review many projects and fix an incorrectly assigned text receipt without returning to the unassigned queue.

## Requirements

- Allow a reviewer to move a text receipt from its current project to another active project.
- Update project totals and receipt lists after reassignment while preserving the original Telegram message, amount, date, and payment mark.
- Do not allow assigning a receipt to an archived project.
- Render project summary cards and project organization panels in one column so an expanded project does not stretch a neighboring card.
- Keep only the selected project's receipt accordion open.
- Provide project creation from a button beside the page title. Show the name form only when requested.
- Show the unassigned receipt and message queue as a full-width single-column section below project management.

## Acceptance criteria

1. A text receipt can be moved from one active project to another from inside its project details.
2. After reassignment, the receipt disappears from the old project, appears in the destination project, and both totals refresh.
3. Archived projects are not offered as destinations.
4. Project cards appear vertically, and opening one shows its details below that project without stretching a neighboring project card.
5. The page header's “Додати проєкт” button reveals the project-name form; saving creates the project immediately.
6. The unassigned queue appears as a single full-width section after the project list.

## Definition of done

- The project reassignment API and database update are implemented.
- The Ukrainian UI supports text receipt reassignment and the requested single-column layout.
- The project feature spec and task breakdown are updated.
- The React UI builds and the local containers start cleanly.
