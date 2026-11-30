# Feature 1 — Secure Workspace Access

## Purpose

Protect the private receipt inbox with an explicit authentication mode. In a single-computer local deployment, the UI is loopback-only and FastAPI uses a local identity without Cloudflare. In a Cloudflare deployment, Access authenticates the browser session and FastAPI independently verifies the signed identity assertion on every application request.

## Scope

- Cloudflare Access email allow policy for up to two reviewers.
- FastAPI verification of `Cf-Access-Jwt-Assertion` signature, issuer, audience, expiration, and not-before claims using the configured Cloudflare JWKS.
- Application email allowlist check after cryptographic JWT validation.
- Consistent 401/403 responses for missing, invalid, untrusted, or disallowed identity.
- CSRF protection for browser mutations.
- Append-only audit records with verified issuer, subject, email, request action, and timestamp.
- Private ingress assumptions: UI through Cloudflare Tunnel/Access; app and worker/database are not public.
- Local mode for a single computer, without Cloudflare JWT validation and with a localhost-only origin and loopback UI binding.

## User experience

An allowed reviewer opens the protected site and works without entering a separate app password or manually handling a JWT. A visitor who is not admitted by Access cannot see the application. The reviewer identity shown to the app is taken only from a valid signed assertion, never from an unsigned email header.

## Requirements

1. In `cloudflare` mode, the API must reject every non-health request without a valid Access JWT. In `local` mode, it may assign the fixed local identity only when `PUBLIC_ORIGIN` is a localhost origin.
2. The verifier must enforce RS256 signature verification from the configured team JWKS, exact issuer, expected application audience, `exp`, `nbf`, `sub`, and `email` claims.
3. The email claim must match one of at most two configured reviewer emails, case-insensitively.
4. The app must not trust or use `CF-Access-Authenticated-User-Email` or any other unsigned identity header.
5. JWTs and credentials must not appear in application logs, user-facing errors, API responses, or audit fields.
6. State-changing browser requests must pass same-origin and CSRF-token checks.
7. Successful verified requests and CSRF denials must produce audit records containing the verified subject/email and a safe action/path.
8. Liveness/readiness routes may be exempt from reviewer auth but must return no user or business data.
9. The UI origin must be reachable only through Cloudflare Access/Tunnel or an equivalent protected ingress. The API, worker, and PostgreSQL ports must not be publicly published.
10. `AUTH_MODE` must explicitly distinguish `local` from `cloudflare`. Local mode must not accept a non-local origin; the default Compose UI bind address remains `127.0.0.1`.

## Configuration

- `CLOUDFLARE_ACCESS_TEAM_DOMAIN`
- `CLOUDFLARE_ACCESS_AUD`
- `ALLOWED_REVIEWER_EMAILS` (one or two comma-separated emails)
- `AUTH_MODE` (`local` or `cloudflare`; default local in Compose)
- `PUBLIC_ORIGIN` (HTTPS origin in Cloudflare mode; localhost origin in local mode)
- `DATABASE_URL`

Cloudflare setup is documented in the repository README. The browser uses its Access session cookie; it does not store or manually attach a long-lived JWT. Access forwards the signed assertion to the application boundary.

## Acceptance criteria

1. In Cloudflare mode, a valid JWT with correct signature, issuer, audience, time claims, subject, and allowlisted email passes and exposes the verified subject/email to route handlers.
2. In Cloudflare mode, missing JWT, bad signature, wrong issuer/audience, expired/not-yet-valid JWT, missing required claim, or unallowlisted email is rejected before route handling.
3. Unsigned identity headers cannot grant access or override verified claims.
4. A browser mutation without the CSRF cookie/header pair or with the wrong Origin is rejected with 403.
5. Successful authenticated requests and CSRF denials are recorded with verified identity and safe request metadata; assertion values and secrets are never stored.
6. `/health/live` and `/health/ready` return only liveness/readiness state without exposing protected information.
7. Compose publishes only the UI ingress; API, worker, and database have no public ports.
8. In local mode, API requests receive the fixed `local@localhost` audit identity without Cloudflare configuration, and non-local origins are rejected at configuration time.

## Definition of done

- The seven task files in `tasks/` are complete.
- API auth, allowlist, CSRF, audit migration/writer, and deployment guidance are implemented.
- Security behavior has automated coverage for local and Cloudflare modes, accepted and rejected assertions, and CSRF cases.
- Container configuration preserves the private service boundary.
- Evaluation records the evidence and any remaining limitations.

## Dependencies and non-goals

This feature is the first application feature and is required before settings or receipt data routes are exposed. Local mode is intended only for a single computer and does not implement local passwords, application-managed sessions, cross-workspace tenancy, or reviewer roles.
