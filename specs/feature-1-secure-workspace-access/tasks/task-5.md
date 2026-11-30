# Task 5 — Add browser CSRF protection

Provide a same-origin CSRF token flow for React and require it on POST, PUT, PATCH, and DELETE requests.

**Acceptance:** Mutations require a matching CSRF cookie/header token and the configured origin (HTTPS for Cloudflare mode, localhost for local mode); bad/missing values return 403.

**Definition of done:** Cookie is host-only, SameSite=Strict, Secure in Cloudflare/HTTPS mode, and no permissive cross-origin policy is added.

**Status:** Implemented; browser flow remains unverified.
