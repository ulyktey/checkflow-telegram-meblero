# Feature 1 — Evaluation

## Implementation status

Core configuration now supports explicit `local` and `cloudflare` modes. Local mode assigns a fixed `local@localhost` identity, skips Cloudflare assertion validation, allows only localhost origins, and uses a non-Secure CSRF cookie for the loopback HTTP UI. Compose binds the UI only to `127.0.0.1`. Cloudflare mode retains JWT verification, application allowlist, CSRF checks, audit schema/writer, and the three-container ingress configuration. No automated tests or live Cloudflare/PostgreSQL deployment checks have been run.

## Evidence still required

- Valid and invalid JWT claim matrix, including key rotation and missing claims.
- CSRF browser flow with correct and incorrect origins/tokens.
- Audit persistence and append-only trigger against PostgreSQL.
- Confirm only UI ingress is reachable and app/worker/database remain private.
- Review logs and responses for token/secret redaction.
- Verify local mode works without Cloudflare variables, rejects non-local origins, and local mutations pass CSRF checks at `http://127.0.0.1:<port>`.

Feature 1 is not marked complete until the evidence above is recorded.
