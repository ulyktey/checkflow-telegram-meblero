# Feature 20: Multiple Telegram Sources

## Summary

Allow the user to monitor multiple Telegram chats and channels using one connected Telegram user account. The account credentials and encrypted MTProto session are shared; every monitored source has independent configuration, import progress, and polling state.

## User experience

- Settings shows a list of saved chats/channels and lets the user add another accessible dialog without replacing an existing source or signing in again.
- Each source displays its type, current polling state, last successful import, next scheduled import, and any actionable error.
- The user can test access, request an immediate import, set an interval from 5 to 1440 minutes, pause/resume automatic polling, or stop monitoring one source.
- Stopping monitoring removes only that source configuration. Previously imported messages, receipts, projects, and media remain available.
- Existing installations migrate their current source and cursor into the new source list without re-importing existing data.

## Requirements

1. Persist one source record per connected Telegram account and chat ID. Keep peer metadata, cursor, interval, enabled flag, schedule, status, and poll lease per source.
2. Keep Telegram API credentials and the encrypted login session at account scope. Do not require one login per source.
3. Validate a source against the connected account's accessible dialogs before storing it. Reject duplicates clearly.
4. Poll due sources independently and sequentially through the existing worker. Manual polling must target one source. A failure or paused schedule on one source must not prevent other sources from being imported.
5. Keep source data keyed by Telegram chat ID so receipts from multiple chats remain distinguishable and deduplicated correctly.
6. Disallow removing a source while its poll is queued or running. Removing a source must never purge imported data.
7. Migrate the currently selected source, its polling settings and its cursor. Preserve historical messages and albums.
8. Present all source controls and messages in Ukrainian.

## Acceptance criteria

- A user can add at least three accessible chats/channels from the same Telegram session.
- The existing source remains configured when another source is added.
- Each source can be polled manually, paused/resumed, and configured with its own interval.
- The worker advances the correct chat-specific cursor and does not mix messages between sources.
- Duplicate source additions are rejected with a useful message.
- A saved source can be removed after polling finishes; imported records remain.
- A database migration preserves the legacy selected source and its cursor/configuration.

## Definition of done

- Schema migration, account/source persistence, API routes, worker scheduling, and Ukrainian settings UI are implemented.
- Existing installations can apply the migration and keep working.
- Application and worker images build successfully, and containers report healthy after migration.
- Feature tasks below are complete.
