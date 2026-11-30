# Task 4 — Expose only protected UI ingress and keep app, worker, and PostgreSQL ports private

Publish only the loopback-bound UI listener. Keep FastAPI `expose`-only, worker unexposed, and PostgreSQL external/private.

**Acceptance:** Compose has one host port mapping and it is bound to the local interface by default.

**Definition of done:** Changes are reviewable, errors are handled, and evidence is recorded in the feature evaluation when verified.
