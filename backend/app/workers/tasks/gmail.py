"""Gmail synchronization Celery task entry point.

PostgreSQL is the source of truth for run status: a duplicate delivery cannot
process the same run twice because the service claims the row atomically.
"""

from __future__ import annotations

import logging

from app.core.config import settings
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

GMAIL_SYNC_TASK = "app.workers.tasks.gmail.run_gmail_sync"


@celery_app.task(
    name=GMAIL_SYNC_TASK,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def run_gmail_sync_task(sync_run_id: str) -> dict | None:
    """Run one Gmail synchronization using the database-backed service."""

    logger.info("Processing Gmail sync task for run %s", sync_run_id)

    # Imported lazily to keep the worker task module free of import cycles.
    from app.modules.gmail.sync_service import gmail_sync_service

    return gmail_sync_service.run_sync(sync_run_id)


def enqueue_gmail_sync(sync_run_id: str) -> bool:
    """Enqueue a sync run, returning ``False`` on failure.

    The run row itself is PENDING, so a failed publish can be retried by
    calling this again from the sync endpoint; no lost work and no duplicate
    processing because of the atomic claim.
    """

    if not settings.redis_url:
        logger.error(
            "Cannot enqueue Gmail sync for %s: REDIS_URL is not configured. "
            "The run remains PENDING until re-enqueued.",
            sync_run_id,
        )
        return False

    try:
        run_gmail_sync_task.delay(sync_run_id)
    except Exception as exc:
        logger.error(
            "Failed to enqueue Gmail sync for %s. The run remains PENDING until re-enqueued.",
            sync_run_id,
            exc_info=exc,
        )
        return False
    return True
