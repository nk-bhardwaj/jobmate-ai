"""Resume parsing Celery tasks.

PostgreSQL is the source of truth for parsing status and results. Tasks only
trigger the existing parsing service, which performs an atomic database claim
before doing any work. That claim makes duplicate task deliveries harmless.
"""

from __future__ import annotations

import logging

from app.core.config import settings
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

PARSE_RESUME_TASK = "app.workers.tasks.resumes.parse_resume"
RECOVER_RESUME_PARSING_TASK = "app.workers.tasks.resumes.recover_resume_parsing_jobs"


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
    ``None`` for expected failures. Unexpected infrastructure failures raise and
    are retried by Celery. The atomic claim inside the service prevents two
    deliveries from processing the same resume concurrently.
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


@celery_app.task(name=RECOVER_RESUME_PARSING_TASK)
def recover_resume_parsing_jobs() -> dict[str, int]:
    """Re-enqueue pending resumes, recover stale ``PROCESSING`` jobs, and
    re-enqueue discovery runs whose enqueue failed.

    This is the worker-side replacement for the previous in-process FastAPI
    recovery loop. It is scheduled through Celery beat and is safe to run while
    other parse tasks are active because the database claim is atomic.
    """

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


def enqueue_resume_parse(resume_id: str) -> bool:
    """Enqueue a resume parsing task, returning ``False`` on failure.

    Enqueue failures are deliberately non-fatal: the database row remains
    ``PENDING`` and the periodic recovery task will try again later.
    """

    if not settings.redis_url:
        logger.error(
            "Cannot enqueue resume parsing for %s: REDIS_URL is not configured. "
            "The resume remains PENDING for recovery.",
            resume_id,
        )
        return False

    try:
        parse_resume_task.delay(resume_id)
    except Exception:
        logger.exception(
            "Failed to enqueue resume parsing for %s. The resume remains PENDING for recovery.",
            resume_id,
        )
        return False

    return True
