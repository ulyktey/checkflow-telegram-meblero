# Task 3 — Support Telegram-approved login code resend

Persist Telegram's optional `next_type` and timeout, expose an owner-bound resend endpoint, update the encrypted phone code hash, and show a Ukrainian resend action only after Telegram's wait period.

**Acceptance:** The UI reports the initial delivery channel. When Telegram supplies a next channel, the reviewer can request that channel after the timeout; requests before the timeout are rejected. The app never forces SMS or exposes code/session secrets.

**Definition of done:** Migration, API, UI, and this specification are updated; the deployment workflow applies the migration before the app starts.

**Status:** Implemented; live delivery still depends on Telegram's account-specific response and requires VPS verification.
