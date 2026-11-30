# Task 5 — Implement JSON export matching corrected data and excluding credentials and filesystem paths

Implement a filtered and paginated JSON download whose receipt fields come from the canonical reviewer state when present, plus source/project context and effective decision state. Exclude credentials, raw model output, and storage paths.

**Acceptance:** Download is valid JSON with export schema version, timestamps, filters, pagination metadata, and corrected receipt data.

**Definition of done:** Changes are reviewable, errors are handled, and evidence is recorded in the feature evaluation when verified.
