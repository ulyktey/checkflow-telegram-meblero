# Task 5 — Claim PostgreSQL jobs transactionally with leases, bounded retry, and restart recovery

Claim PostgreSQL jobs transactionally with leases, bounded retry, and restart recovery.

**Acceptance:** The task behavior is implemented in the shared application structure and follows the parent feature specification.

**Definition of done:** Changes are reviewable, errors are handled, and evidence is recorded in the feature evaluation when verified.

**Status:** PostgreSQL `SKIP LOCKED` job claims, leases, bounded attempts, retry backoff, and expired-lease recovery are implemented for the extraction worker to consume in Feature 6.
