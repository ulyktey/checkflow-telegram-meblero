# Feature specifications

Each feature has a stable number, an English name, its own `spec.md`, and a `tasks/` folder containing small numbered task files. Feature specifications define scope, requirements, acceptance criteria, and definition of done. Implement features in number order unless the product owner changes the dependency order.

## Feature index

1. [Secure Workspace Access](feature-1-secure-workspace-access/spec.md)
2. [Telegram Source Selection](feature-2-telegram-source-selection/spec.md)
3. [Durable Message Ingestion](feature-3-durable-message-ingestion/spec.md)
4. [Album and Message Context](feature-4-album-and-message-context/spec.md)
5. [Project Discovery and Assignment](feature-5-project-discovery-and-assignment/spec.md)
6. [Receipt Vision Extraction](feature-6-receipt-vision-extraction/spec.md)
7. [Manual Receipt Review](feature-7-manual-receipt-review/spec.md)
8. [Project Totals](feature-8-project-totals/spec.md)
9. [Duplicate Detection and Resolution](feature-9-duplicate-resolution/spec.md)
10. [React User Interface](feature-10-react-user-interface/spec.md)
11. [Versioned API and Export](feature-11-versioned-api-and-export/spec.md)
12. [Containerized Deployment](feature-12-containerized-deployment/spec.md)
13. [Text Message Receipts](feature-13-text-message-receipts/spec.md)
14. [Project Archiving](feature-14-project-archiving/spec.md)
15. [Automatic Text Receipt Extraction](feature-15-automatic-text-receipt-extraction/spec.md)
16. [Project Review and Assignment Layout](feature-16-project-review-and-assignment-layout/spec.md)
17. [Reliable Review, Refresh, and AI Usage](feature-17-review-refresh-and-usage/spec.md)
18. [Project Excel Export and Pagination](feature-18-project-excel-export-and-pagination/spec.md)
19. [Project Deletion and Receipt Retention](feature-19-project-deletion-and-receipt-retention/spec.md)
20. [Multiple Telegram Sources](feature-20-multiple-telegram-sources/spec.md)

Features 1–12 have implementation work recorded in their evaluation files. Their database-backed, Telegram, Cloudflare Access, provider, and browser acceptance evidence remains environment-dependent and is listed per feature. Feature 4 includes a later-poll context refresh so nearby standalone text can still be associated when it arrives after its album.

Feature 13 adds text-based expense receipts as first-class receipts and combines them with image receipts in project assignment, review, and totals. Feature 14 adds project archiving and inline project receipt details.
Feature 15 uses the configured OpenAI model to classify plain Telegram messages, extract a UAH amount and explicit project name, automatically record high-confidence expenses, and leave uncertain messages for reviewer correction.
Feature 16 allows text receipts to be moved between projects and presents project accordions and assignment controls in a clear single-column layout with project creation in the page header.
Feature 17 makes manual refreshes reliable, exposes active extraction processing in review, supports quick receipt reassignment, and records per-model OpenAI token usage and estimated cost in settings.
Feature 18 adds a selectable project Excel export and scales project summaries with creation-date sorting and configurable pagination.
Feature 19 adds permanent project deletion that removes its receipt records and original image files to recover storage. Migration 016 adds tombstones so overlapping Telegram polls do not download intentionally deleted messages again.
Feature 20 allows one connected Telegram account to monitor multiple chats and channels, each with its own polling schedule and import cursor.
