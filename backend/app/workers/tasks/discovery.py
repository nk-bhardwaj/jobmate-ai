"""Job discovery Celery tasks.

PostgreSQL is the source of truth for run status. Tasks only trigger the
existing discovery service, which performs an atomic database claim before
doing any work. That claim makes duplicate task deliveries harmless: a run
already PROCESSING, COMPLETED, or FAILED is never reprocessed.
"""

from __future__ import annotations

import logging

from app.core.config import settings
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

DISCOVERY_RUN_TASK = "app.workers.tasks.discovery.run_job_discovery"


@celery_app.task(
    name=DISCOVERY_RUN_TASK,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def run_job_discovery_task(discovery_run_id: str) -> dict | None:
    """Run one job discovery run using the existing database-backed service.

    The service records ``COMPLETED``/``FAILED`` in PostgreSQL and returns
    ``None`` for permanent failures (insufficient resume data, ownership
    problems, every provider failing). Transient infrastructure failures
    raise and are retried by Celery — the service resets the run to ``PENDING``
    so the retry can re-claim it, and marks the run ``FAILED`` once its attempt
    budget is exhausted. The atomic claim prevents two deliveries from
    processing the same run concurrently. A completed run then gets a bounded
    batch of job matches (same task, so a completed run is never re-claimed).
    """

    logger.info("Processing job discovery task for run %s", discovery_run_id)

    # Imported lazily to avoid a circular import between the jobs package and
    # the worker task module (same pattern as the resume tasks).
    from app.modules.jobs.discovery_service import discovery_service

    result = discovery_service.run_discovery(discovery_run_id)

    if result is not None:
        # Runs in this same Celery task: a completed run is never re-claimed,
        # so matching happens exactly once per successful run.
        from app.modules.jobs.matching import match_jobs_for_discovery_run

        match_jobs_for_discovery_run(discovery_run_id)

    return result


def recover_pending_discovery_runs() -> list[str]:
    """Return ids of ``PENDING`` runs stuck because their enqueue failed."""

    from app.modules.jobs.discovery_service import discovery_service

    return discovery_service.recover_pending_runs()


def enqueue_job_discovery(discovery_run_id: str) -> bool:
    """Enqueue a discovery run, returning ``False`` on failure.

    Enqueue failures are deliberately non-fatal: the run row remains
    ``PENDING`` and can be re-enqueued once Redis is available.
    """

    if not settings.redis_url:
        logger.error(
            "Cannot enqueue job discovery for %s: REDIS_URL is not configured. "
            "The run remains PENDING until re-enqueued.",
            discovery_run_id,
        )
        return False

    try:
        run_job_discovery_task.delay(discovery_run_id)
    except Exception as exc:
        logger.error(
            "Failed to enqueue job discovery for %s. The run remains PENDING until re-enqueued.",
            discovery_run_id,
            exc_info=exc,
        )
        return False

    return True
