# Feature 12 — Containerized Deployment

## Purpose
Package one application as three independently runnable containers with shared Python code.

## Requirements
- Repository root contains `Dockerfile.app`, `Dockerfile.worker`, `Dockerfile.ui`, `compose.yaml`, and one root `pyproject.toml` for Python app/worker/shared packages.
- `application/` contains `app/`, `worker/`, `shared/`, and `ui/`.
- Build all containers from repository root; do not create separate Python projects for API and worker.
- Run UI, FastAPI app, and worker as the three application containers.
- PostgreSQL remains a private external service; media is stored on private persistent volume/storage.
- Publish only protected UI ingress; keep API, worker, and database private.
- Keep this application independent from Bill Extractor packages and database.

## Acceptance criteria
1. The three container images build from the root project configuration.
2. App and worker use shared database/config/domain modules.
3. PostgreSQL and media persist across container restart and are not publicly exposed.
4. No Bill Extractor code is imported or required.

## Definition of done
Build/run guidance, configuration and secret handling, health checks, migration/backup guidance, and deployment evidence are complete.
