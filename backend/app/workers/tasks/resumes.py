"""Resume parsing Celery tasks.

PostgreSQL is the source of truth for parsing status and results. Tasks only
trigger the existing parsing service, which performs an atomic database claim
before doing any work. That claim makes duplicate task deliveries harmless.
"""

from __future__ import annotations

import logging

import redis

from app.core.config import settings
from app.workers.celery_app import celery_app
from app.workers.tasks.locks import (
    ENQUEUE_LOCK_TTL_SECONDS,
    RECOVERY_LOCK_TTL_SECONDS,
    acquire_lock,
    release_lock,
)

logger = logging.getLogger(__name__)

PARSE_RESUME_TASK = "app.workers.tasks.resumes.parse_resume"
RECOVER_RESUME_PARSING_TASK = "app.workers.tasks.resumes.recover_resume_parsing_jobs"

_RECOVERY_LOCK_KEY = "jobmate:lock:recover_resume_parsing_jobs"


def _enqueue_lock_key(resume_id: str) -> str:
    return f"jobmate:enqueue:{PARSE_RESUME_TASK}:{resume_id}"


@celery_app.task(
    name=PARSE_RESUME_TASK,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def parse_resume_task(resume_id: str) -> dict | None:
    """Parse one resume using the existing database-backed service.

    The service records ``COMPLETED``/``FAILED`` in PostgreSQL and returns
    ``None`` for expected failures. Unexpected infrastructure failures raise
    and are retried by Celery. The atomic claim inside the service prevents
    two deliveries from processing the same resume concurrently.
    """

    logger.info("Processing resume parsing task for resume %s", resume_id)

    # Imported lazily to avoid a circular import between the resumes package
    # (which exposes the API router) and the worker task module.
    from app.modules.jobs.discovery_service import ensure_discovery_run_for_resume
    from app.modules.resumes.service import resume_service
    from app.workers.tasks.discovery import enqueue_job_discovery

    result = resume_service.parse_resume(resume_id)

    # Kick off job discovery once the resume is parsed. Idempotent, so retries
    # and duplicate deliveries do not create extra runs.
    discovery_run_id = ensure_discovery_run_for_resume(resume_id)
    if discovery_run_id is not None and not enqueue_job_discovery(discovery_run_id):
        # Let Celery retry the task; the run stays PENDING for recovery.
        raise RuntimeError(f"Failed to enqueue job discovery for run {discovery_run_id}")

    return result


def _run_recovery() -> dict[str, int]:
    """Execute the recovery logic without the distributed lock."""
    # Imported lazily to avoid a circular import between the resumes package
    # (which exposes the API router) and the worker task module.
    from app.modules.resumes.service import resume_service
    from app.workers.tasks.discovery import (
        enqueue_job_discovery,
        recover_pending_discovery_runs,
    )

    resume_ids = resume_service.recover_incomplete_jobs()
    enqueued = sum(1 for resume_id in resume_ids if enqueue_resume_parse(resume_id))

    discovery_run_ids = recover_pending_discovery_runs()
    discovery_enqueued = sum(1 for run_id in discovery_run_ids if enqueue_job_discovery(run_id))

    if resume_ids:
        logger.info(
            "Resume parsing recovery found %d job(s) and enqueued %d",
            len(resume_ids),
            enqueued,
        )
    if discovery_run_ids:
        logger.info(
            "Job discovery recovery found %d run(s) and enqueued %d",
            len(discovery_run_ids),
            discovery_enqueued,
        )

    return {
        "found": len(resume_ids),
        "enqueued": enqueued,
        "discovery_found": len(discovery_run_ids),
        "discovery_enqueued": discovery_enqueued,
    }


def _recovery_result() -> dict[str, int]:
    """Run the recovery, serializing executions with a Redis lock.

    If another recovery holds the lock, this execution is skipped and a
    zeroed result is returned; the next beat tick will retry.
    """
    if settings.redis_url is None:
        # Redis unavailable: run without the lock.
        return _run_recovery()

    redis_client = redis.Redis.from_url(settings.redis_url)
    acquired, token = acquire_lock(
        redis_client, _RECOVERY_LOCK_KEY, RECOVERY_LOCK_TTL_SECONDS
    )
    if acquired is None:
        # Redis error: run without the lock (best effort).
        return _run_recovery()
    if not acquired:
        # Another recovery execution holds the lock.
        return {
            "found": 0,
            "enqueued": 0,
            "discovery_found": 0,
            "discovery_enqueued": 0,
        }
    try:
        return _run_recovery()
    finally:
        release_lock(redis_client, _RECOVERY_LOCK_KEY, token)


@celery_app.task(name=RECOVER_RESUME_PARSING_TASK)
def recover_resume_parsing_jobs() -> dict[str, int]:
    """Re-enqueue pending resumes, recover stale ``PROCESSING`` jobs, and
    re-enqueue discovery runs whose enqueue failed.

    This is the worker-side replacement for the previous in-process FastAPI
    recovery loop. It is scheduled through Celery beat and is safe to run
    while other parse tasks are active because the database claim is atomic.
    """
    return _recovery_result()


def enqueue_resume_parse(resume_id: str) -> bool:
    """Enqueue a resume parsing task, returning ``False`` on failure.

    The dedup lock is acquired with an ownership token and a finite TTL
    from acquisition. If the lock is not acquired, another enqueuer has
    already published (or is publishing) this task — treat as done. If the
    publish fails, the lock is released so a later recovery tick can retry.
    The database atomic claim remains the authority preventing duplicate
    processing.
    """

    if not settings.redis_url:
        logger.error(
            "Cannot enqueue resume parsing for %s: REDIS_URL is not configured. "
            "The resume remains PENDING for recovery.",
            resume_id,
        )
        return False

    try:
        redis_client = redis.Redis.from_url(settings.redis_url)
    except Exception:
        # Redis client unavailable: publish without the dedup lock.
        try:
            parse_resume_task.delay(resume_id)
            return True
        except Exception:
            logger.exception(
                "Failed to enqueue resume parsing for %s. The resume remains "
                "PENDING for recovery.",
                resume_id,
            )
            return False

    key = _enqueue_lock_key(resume_id)
    acquired, token = acquire_lock(redis_client, key, ENQUEUE_LOCK_TTL_SECONDS)

    if acquired is None:
        # Redis lock failed: fall through and publish without the lock.
        try:
            parse_resume_task.delay(resume_id)
            return True
        except Exception:
            logger.exception(
                "Failed to enqueue resume parsing for %s. The resume remains "
                "PENDING for recovery.",
                resume_id,
            )
            return False

    if not acquired:
        # Lock held by another enqueuer: the task is (or will be) enqueued.
        return True

    try:
        parse_resume_task.delay(resume_id)
    except Exception:
        logger.exception(
            "Failed to enqueue resume parsing for %s. The resume remains "
            "PENDING for recovery.",
            resume_id,
        )
        release_lock(redis_client, key, token)
        return False

    return True
