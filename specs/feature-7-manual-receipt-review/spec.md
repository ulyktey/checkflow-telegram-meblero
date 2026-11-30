# Feature 7 — Manual Receipt Review

## Purpose
Let a reviewer correct incomplete extraction, especially a missing payable total, using the original receipt and Telegram evidence.

## Requirements
- Show original image, extracted values, source chat/time/caption/album, and processing status.
- Keep successfully extracted payable totals out of the manual review queue when project and currency are resolved; default a missing currency to UAH and record the automatic confirmation.
- Allow correction of total/currency, date, document type, payment mark, and project.
- Allow manual entry of a missing total without rerunning vision.
- Provide save, confirm, reject, and duplicate-resolution actions with validation.
- Preserve model output and append before/after audit events for every correction.
- Keep reviewer decisions in canonical receipt state separate from immutable extraction candidates.
- Serve original images only through the authenticated API with private, no-store responses.

## Acceptance criteria
1. Missing-total candidates are discoverable and labeled “Amount missing”; automatically confirmed totals are not in the actionable review queue.
2. Reviewer can enter amount/currency, save, and confirm from receipt detail.
3. Corrections preserve original extraction and create an audit entry.
4. Confirmation requires a valid total and resolved project; reject removes candidate from confirmed totals.
5. Possible-duplicate and duplicate decisions are visible, validated, and included in the append-only review history.

## Definition of done
Review list/detail UI, correction API, validation/state rules, audit history, and acceptance evidence are complete.
