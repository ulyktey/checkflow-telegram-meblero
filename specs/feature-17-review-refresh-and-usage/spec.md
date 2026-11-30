# Feature 17: Reliable Review, Refresh, and AI Usage

## Goal

Make displayed receipt and project data easy to refresh, make processing state visible, support quick receipt reassignment, and show historical OpenAI token usage with an estimated model cost.

## Requirements

- Every manual refresh action requests fresh API data, prevents duplicate clicks while in progress, shows an updating label, and reports success or an actionable error in Ukrainian.
- Browser caching must not cause a refresh to return stale API responses.
- Receipt review supports a distinct **Обробляється** filter for queued, running, and retry-wait extraction jobs. The processing state must not be confused with a completed extraction or a human review decision.
- The selected receipt displays its Telegram source message and available receipt facts: document type, date, payment mark, extracted amount and evidence, model provenance, and file type/download state.
- A reviewer can move the selected receipt to another active project with a quick action beside the existing receipt decisions. The chosen project is persisted, appears in project totals, and the receipt returns to review status after an edit.
- Settings show lifetime token totals grouped by model, number of requests, input/cached-input/output tokens, and estimated USD cost. A daily history is available for the latest 90 days.
- OpenAI usage records contain only model, operation category, token counts, and timestamp; never prompt text, receipt content, credentials, or response text.
- Costs use published per-model pricing. If a model has no configured price, display its usage and indicate that cost is unavailable instead of guessing.
- The UI remains Ukrainian.

## Acceptance Criteria

1. Clicking any refresh button disables it until the request completes, fetches current API data without browser cache, and visibly reports the result.
2. A receipt with queued, processing, or retry-wait extraction appears under **Обробляється**; a completed extraction is shown as **Розпізнано** and not as processing.
3. The receipt review panel shows original Telegram text plus the extraction/document information available for that receipt.
4. Moving a receipt to a different active project updates its project assignment and the displayed project totals without a full page reload.
5. Each successful OpenAI response with usage metadata is recorded for both image extraction and Telegram text analysis.
6. Settings show lifetime model totals and daily history, and calculate an estimated USD amount using the configured model rates.
7. The usage endpoint never returns credentials or message/receipt content.

## Definition of Done

- API, PostgreSQL migration, worker usage recording, React UI, and this feature specification are present.
- Manual refresh controls cover project summaries, projects/assignments, review queue, extraction list, inbox albums, and usage history.
- Python and UI production builds complete successfully; no secrets or source text are stored in usage telemetry.

## Current Pricing Basis

The initial rate table covers `gpt-6-luna`: $0.10 / 1M uncached input tokens, $0.01 / 1M cached input tokens, and $0.50 / 1M output tokens. Rates must be reviewed when adding or changing models. See [OpenAI API model pricing](https://developers.openai.com/api/docs/models/gpt-6-luna).
