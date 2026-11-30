# Task 2 — Verify Cloudflare Access JWTs

Implement JWKS-based signature validation for the `Cf-Access-Jwt-Assertion` header.

**Acceptance:** Enforce RS256, exact issuer, application audience, `exp`, `nbf`, `sub`, and `email`; use the configured team's JWKS endpoint with key rotation support; return a verified identity object.

**Definition of done:** Invalid tokens fail closed and token/JWKS details are not returned to clients.

**Status:** Implemented; token acceptance/rejection cases remain unverified.
