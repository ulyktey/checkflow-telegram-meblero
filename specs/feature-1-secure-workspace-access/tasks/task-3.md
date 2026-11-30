# Task 3 — Protect API request handling

Add FastAPI middleware or dependency that authenticates every browser-facing API request before route execution according to the configured mode.

**Acceptance:** Cloudflare mode rejects missing/invalid assertions and disallowed identities; local mode assigns only the fixed local identity; health endpoints expose no business data; unsigned identity headers cannot override identity.

**Definition of done:** Route handlers receive only the verified identity from request state/dependency injection.

**Status:** Implemented; HTTP behavior remains unverified.
