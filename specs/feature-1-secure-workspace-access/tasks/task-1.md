# Task 1 — Centralize access configuration

Add typed configuration for `AUTH_MODE=local|cloudflare`, conditional Cloudflare team domain/app audience, mode-appropriate origin, Compose-built database URL, and encryption key. Reviewer admission is configured in Cloudflare Access.

**Acceptance:** Cloudflare values are required only in Cloudflare mode; local mode accepts only localhost origins. Reviewer list accepts one or two distinct addresses when applicable; secret values are represented as secrets and are not logged.

**Definition of done:** API and worker import the same validated settings module; `.env.example` contains placeholders only.

**Status:** Implemented; runtime configuration validation is not yet independently verified.
