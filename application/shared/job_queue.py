"""PostgreSQL-backed processing job claims and restart recovery."""

from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import text

from shared.audit import engine

MAX_ATTEMPTS = 5


class JobLeaseLost(RuntimeError):
    """The caller no longer owns a processing job."""


def recover_expired_jobs() -> int:
    with engine.begin() as connection:
        result = connection.execute(
            text(
                """UPDATE processing_jobs
                   SET status = CASE WHEN attempt_count >= :max_attempts THEN 'failed' ELSE 'queued' END,
                       available_at = now(), lease_expires_at = NULL, lease_token = NULL,
                       last_error_code = COALESCE(last_error_code, 'worker_lease_expired'),
                       updated_at = now()
                   WHERE status = 'processing'
                     AND lease_expires_at IS NOT NULL
                     AND lease_expires_at <= now()"""
            ),
            {"max_attempts": MAX_ATTEMPTS},
        )
        return result.rowcount


def claim_due_jobs(limit: int = 10, lease_minutes: int = 5) -> list[dict]:
    lease_token = uuid4()
    with engine.begin() as connection:
        rows = connection.execute(
            text(
                """WITH due AS (
                     SELECT id FROM processing_jobs
                     WHERE status IN ('queued', 'retry_wait')
                       AND available_at <= now()
                       AND attempt_count < :max_attempts
                     ORDER BY available_at, created_at
                     FOR UPDATE SKIP LOCKED
                     LIMIT :limit
                   )
                   UPDATE processing_jobs AS job
                   SET status = 'processing', attempt_count = job.attempt_count + 1,
                       lease_expires_at = now() + (:lease_minutes * interval '1 minute'),
                       lease_token = :lease_token,
                       updated_at = now()
                   FROM due WHERE job.id = due.id
                   RETURNING job.id, job.media_file_id, job.job_type, job.schema_version,
                             job.attempt_count, job.lease_expires_at"""
            ),
            {
                "max_attempts": MAX_ATTEMPTS,
                "limit": limit,
                "lease_minutes": lease_minutes,
                "lease_token": str(lease_token),
            },
        ).mappings().all()
    return [{**dict(row), "lease_token": lease_token} for row in rows]


def renew_job_lease(job_id: UUID, lease_token: UUID, lease_minutes: int = 5) -> None:
    with engine.begin() as connection:
        result = connection.execute(
            text(
                """UPDATE processing_jobs
                   SET lease_expires_at = now() + (:lease_minutes * interval '1 minute'),
                       updated_at = now()
                   WHERE id = :id AND status = 'processing' AND lease_token = :lease_token"""
            ),
            {"id": str(job_id), "lease_token": str(lease_token), "lease_minutes": lease_minutes},
        )
        if result.rowcount != 1:
            raise JobLeaseLost("Processing job lease was lost")


def complete_job(job_id: UUID, lease_token: UUID) -> None:
    with engine.begin() as connection:
        result = connection.execute(
            text(
                """UPDATE processing_jobs
                   SET status = 'completed', lease_expires_at = NULL, lease_token = NULL,
                       last_error_code = NULL, updated_at = now()
                   WHERE id = :id AND status = 'processing' AND lease_token = :lease_token"""
            ),
            {"id": str(job_id), "lease_token": str(lease_token)},
        )
        if result.rowcount != 1:
            raise JobLeaseLost("Processing job lease was lost")


def retry_job(job_id: UUID, lease_token: UUID, error_code: str) -> None:
    with engine.begin() as connection:
        result = connection.execute(
            text(
                """UPDATE processing_jobs
                   SET status = CASE WHEN attempt_count >= :max_attempts THEN 'failed' ELSE 'retry_wait' END,
                       available_at = now() + (LEAST(60, POWER(2, GREATEST(0, attempt_count - 1))) * interval '1 minute'),
                       lease_expires_at = NULL, lease_token = NULL,
                       last_error_code = :error_code, updated_at = now()
                   WHERE id = :id AND status = 'processing' AND lease_token = :lease_token"""
            ),
            {
                "id": str(job_id),
                "lease_token": str(lease_token),
                "error_code": error_code,
                "max_attempts": MAX_ATTEMPTS,
            },
        )
        if result.rowcount != 1:
            raise JobLeaseLost("Processing job lease was lost")
