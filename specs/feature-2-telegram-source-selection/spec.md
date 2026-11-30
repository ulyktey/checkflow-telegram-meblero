# Feature 2 — Telegram Source Selection

## Purpose
Let an allowlisted reviewer connect a Telegram user account and select exactly one chat or channel as the receipt source.

## Requirements
- Use Telegram MTProto with the connected user's account; do not use a bot token or send messages.
- Support Telegram API ID/hash, one-time login code, and optional 2FA challenge.
- List only dialogs accessible to the connected account, showing title and type.
- Save one stable dialog ID as the active source; require a deliberate save/confirmation to change it.
- Store Telegram session credentials and the short-lived login challenge phone encrypted; never return them after save.
- Provide connection status, test poll, pause/resume, reconnect, and disconnect controls.

## Acceptance criteria
1. Reviewer can complete code/2FA login and see accessible dialogs.
2. Reviewer can select and save one chat/channel; status shows the saved source.
3. An inaccessible dialog cannot be selected; no other dialog is read by background processing.
4. Pausing/disconnecting stops future reads and preserves imported data and cursor.
5. Session credentials are masked and excluded from logs/API/export.

## Definition of done
Settings API and UI, encrypted session persistence, dialog/source state, recoverable login states, and acceptance evidence are complete.
