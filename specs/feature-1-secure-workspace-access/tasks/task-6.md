# Task 6 — Persist verified access audit events

Add the append-only audit schema and writer for verified access identity and safe request metadata.

**Acceptance:** Authenticated requests and CSRF denials record issuer, subject, allowlisted email, action, method, path, and timestamp; no JWT, credential, or secret is stored.

**Definition of done:** Migration and API writer share a documented schema and audit write failures are observable without logging secrets.

**Status:** Append-only migration and request audit writer implemented; persistence and failure behavior remain unverified.
