# Task 4 — Enforce reviewer allowlist

After JWT verification, compare the verified email claim against the configured one-or-two-email allowlist case-insensitively.

**Acceptance:** A valid JWT for a non-allowlisted email is denied. Duplicate or more than two configured reviewers fail configuration validation.

**Definition of done:** No route or UI-provided email can bypass the verified claim check.

**Status:** Implemented; allowlist edge cases remain unverified.
