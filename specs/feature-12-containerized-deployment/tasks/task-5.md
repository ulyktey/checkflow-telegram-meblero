# Task 5 — Configure private persistent media storage, environment settings, and secret injection

Use a named persistent media volume shared by app and worker, exclude secrets and local data from Docker build context, and inject runtime settings from the protected environment.

**Acceptance:** Restarting containers preserves media; app encryption and provider/Telegram secrets are not copied into images.

**Definition of done:** Changes are reviewable, errors are handled, and evidence is recorded in the feature evaluation when verified.
