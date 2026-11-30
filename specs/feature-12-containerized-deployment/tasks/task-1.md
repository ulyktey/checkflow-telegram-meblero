# Task 1 — Create root Dockerfile

Create root Dockerfile.app, Dockerfile.worker, and Dockerfile.ui using repository-root build context. Run the Python images as the same unprivileged UID so they can share the media volume.

**Acceptance:** Each image installs/builds from the root project layout and starts only its API, worker, or UI process.

**Definition of done:** Changes are reviewable, errors are handled, and evidence is recorded in the feature evaluation when verified.
