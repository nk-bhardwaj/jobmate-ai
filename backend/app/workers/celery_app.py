"""Centralized Celery application configuration.

The broker and result backend are both derived from ``REDIS_URL`` so no
connection details or credentials are committed to source control. PostgreSQL
remains the source of truth for application data; Redis only transports tasks
and stores short-lived task results.
"""

from __future__ import annotations

from celery import Celery
from celery.signals import worker_init, worker_shutdown

from app.core.config import settings

CELERY_APP_NAME = "jobmate"
RESUME_PARSING_RECOVERY_TASK = "app.workers.tasks.resumes.recover_resume_parsing_jobs"
RESUME_PARSING_RECOVERY_INTERVAL_SECONDS = 60.0

TASK_MODULES = [
    "app.workers.tasks.resumes",
    "app.workers.tasks.discovery",
    "app.workers.tasks.gmail",
]


def create_celery_app(redis_url: str | None = None) -> Celery:
    """Create a Celery application using the centralized Redis configuration.

    ``redis_url`` is an optional override used by tests. In normal operation the
    value comes from ``REDIS_URL`` via :data:`app.core.config.settings`.
    """

    url = redis_url if redis_url is not None else settings.redis_url

    app = Celery(
        CELERY_APP_NAME,
        broker=url,
        backend=url,
        include=TASK_MODULES,
    )

    app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
        # Acknowledge after the task completes so a crashed worker does not
        # silently lose work. Combined with the database claim in the parsing
        # service, duplicate deliveries cannot process the same resume twice.
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,
        broker_connection_retry_on_startup=True,
        # Retrying publishes rides out transient broker/DNS outages (9 attempts
        # spanning ~35s); if the window exhausts, callers leave rows PENDING
        # for the recovery sweep/beat to retry.
        task_publish_retry=True,
        task_publish_retry_policy={
            "max_retries": 8,
            "interval_start": 1.0,
            "interval_step": 1.0,
            "interval_max": 10.0,
        },
        # Task results are transient. Application state lives in PostgreSQL.
        result_expires=3600,
        beat_schedule={
            "recover-resume-parsing-jobs": {
                "task": RESUME_PARSING_RECOVERY_TASK,
                "schedule": RESUME_PARSING_RECOVERY_INTERVAL_SECONDS,
            },
        },
    )

    return app


celery_app = create_celery_app()


# Initialize / close the database connection pool when the worker process
# starts and stops. These signals fire in the worker process that executes
# tasks, ensuring the pool is ready before any task runs.
@worker_init.connect
def _worker_init(**kwargs):
    from app.core.database import db_pool

    db_pool.startup()


@worker_shutdown.connect
def _worker_shutdown(**kwargs):
    from app.core.database import db_pool

    db_pool.shutdown()


# Standard alias so `celery -A app.workers.celery_app worker` and
# `celery -A app.workers.celery_app beat` can discover the application.
app = celery_app
