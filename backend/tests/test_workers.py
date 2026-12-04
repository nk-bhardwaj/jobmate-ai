from unittest.mock import patch

from app.core.config import settings
from app.workers.celery_app import (
    RESUME_PARSING_RECOVERY_INTERVAL_SECONDS,
    RESUME_PARSING_RECOVERY_TASK,
    celery_app,
    create_celery_app,
)
from app.workers.tasks.resumes import (
    enqueue_resume_parse,
    parse_resume_task,
    recover_resume_parsing_jobs,
)


def test_create_celery_app_uses_redis_url_for_broker_and_backend():
    app = create_celery_app("redis://example:6379/0")

    assert app.conf.broker_url == "redis://example:6379/0"
    assert app.conf.result_backend == "redis://example:6379/0"


def test_celery_serialization_and_duplicate_safety_configuration():
    assert celery_app.conf.task_serializer == "json"
    assert celery_app.conf.result_serializer == "json"
    assert celery_app.conf.accept_content == ["json"]
    assert celery_app.conf.task_acks_late is True
    assert celery_app.conf.task_reject_on_worker_lost is True
    assert celery_app.conf.worker_prefetch_multiplier == 1


def test_beat_schedule_recovers_resume_parsing_jobs():
    entry = celery_app.conf.beat_schedule["recover-resume-parsing-jobs"]

    assert entry["task"] == RESUME_PARSING_RECOVERY_TASK
    assert entry["schedule"] == RESUME_PARSING_RECOVERY_INTERVAL_SECONDS


def test_enqueue_resume_parse_dispatches_task(monkeypatch):
    monkeypatch.setattr(settings, "redis_url", "redis://example:6379/0")

    with patch("app.workers.tasks.resumes.parse_resume_task.delay") as delay:
        assert enqueue_resume_parse("resume-1") is True

    delay.assert_called_once_with("resume-1")


def test_enqueue_resume_parse_skips_without_redis_url(monkeypatch):
    monkeypatch.setattr(settings, "redis_url", None)

    with patch("app.workers.tasks.resumes.parse_resume_task.delay") as delay:
        assert enqueue_resume_parse("resume-1") is False

    delay.assert_not_called()


def test_enqueue_resume_parse_handles_broker_failure(monkeypatch):
    monkeypatch.setattr(settings, "redis_url", "redis://example:6379/0")

    with patch(
        "app.workers.tasks.resumes.parse_resume_task.delay",
        side_effect=RuntimeError("broker unavailable"),
    ):
        assert enqueue_resume_parse("resume-1") is False


def test_parse_resume_task_calls_existing_service():
    with patch(
        "app.modules.resumes.service.resume_service.parse_resume",
        return_value={"id": "resume-1"},
    ) as parse_resume:
        result = parse_resume_task.run("resume-1")

    assert result == {"id": "resume-1"}
    parse_resume.assert_called_once_with("resume-1")


def test_recover_resume_parsing_jobs_enqueues_each_job():
    with (
        patch(
            "app.modules.resumes.service.resume_service.recover_incomplete_jobs",
            return_value=["resume-1", "resume-2"],
        ) as recover,
        patch(
            "app.workers.tasks.resumes.enqueue_resume_parse",
            side_effect=[True, False],
        ) as enqueue,
    ):
        result = recover_resume_parsing_jobs.run()

    assert result == {"found": 2, "enqueued": 1}
    recover.assert_called_once_with()
    assert [call.args[0] for call in enqueue.call_args_list] == ["resume-1", "resume-2"]
