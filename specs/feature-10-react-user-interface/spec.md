# Feature 10 — React User Interface

## Purpose
Provide the browser experience for setup, projects, receipt review, and corrections.

## Requirements
- Build a React single-page UI in the UI container, served as static assets, with direct-linkable Settings, Inbox, Projects, and Review screens.
- Include Telegram source/polling settings, server-configured OpenAI status and token usage, a project dashboard with receipt details expanded inline under the selected project, global review/unassigned queues for image and text messages, and receipt detail.
- Use same-origin versioned API; never connect directly to Telegram, OpenAI, or PostgreSQL.
- Support mobile/desktop, keyboard navigation, visible focus, accessible labels, and readable empty/loading/error states.
- Clearly label missing amount, unknown project, payment-unconfirmed, extraction failure, and possible duplicate.
- OpenAI model and API key can only be set through server environment variables. Keep the API key and model configuration controls out of the UI; display configuration status and token usage.

## Acceptance criteria
1. Reviewer can configure Telegram source/polling in Settings and view whether the server has OpenAI configured, without editing its model or API key.
2. Reviewer can inspect project totals, expand receipts directly under a project card, and assign unassigned media.
3. Reviewer can search/filter the global receipt queue, open source image/context, and correct/confirm/reject a candidate.
4. The Settings, Projects, and Review screens support direct hash links, mobile layouts, keyboard access, and clear loading/empty/error states.

## Definition of done
All feature screens, API integration, accessible states, responsive behavior, and evidence are complete.
