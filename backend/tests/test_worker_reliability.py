"""Tests for Celery reliability changes: DB pool lifecycle, Redis enqueue locks,
and recovery overlap locks. No live DB or Redis required."""

from __future__ import annotations

import uuid
from unittest.mock import MagicMock, patch

import pytest

from app.core.config import settings as _settings
from app.core.database import db_pool, get_db_connection
from app.workers.celery_app import _worker_init, _worker_shutdown
from app.workers.tasks.discovery import enqueue_job_discovery
from app.workers.tasks.locks import acquire_lock, release_lock
from app.workers.tasks.resumes import _recovery_result, enqueue_resume_parse

# ---- Fake Redis for tests ----


class FakeRedis:
    """Minimal fake redis client for test purposes."""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}  # key -> value

    def set(self, key: str, value: str, nx: bool = False, ex=None) -> bool | None:
        """SET key value NX EX seconds.
        Returns True on success, None if nx and key already exists."""
        if nx and key in self.store:
            return None
        self.store[key] = value
        return True

    def exists(self, key: str) -> bool:
        return key in self.store

    def delete(self, key: str) -> None:
        self.store.pop(key, None)

    def eval(self, lua: str, numkeys: int, key: str, token: str) -> int:
        """Simple Lua compare-and-delete: only delete if value==token."""
        import re

        keys_match = re.findall(r"KEYS\[(\d+)\]", lua)
        argv_match = re.findall(r"ARGV\[(\d+)\]", lua)
        if not keys_match or not argv_match:
            return 0
        if self.store.get(key) == token:
            self.store.pop(key, None)
            return 1
        return 0


# ---- DB pool lifecycle tests ----


def test_get_db_connection_raises_when_pool_not_initialized():
    original_pool = db_pool._pool
    db_pool._pool = None
    try:
        with (
            pytest.raises(RuntimeError, match="Database pool not initialized"),
            get_db_connection(),
        ):
            pass
    finally:
        db_pool._pool = original_pool


def test_get_db_connection_uses_pool_when_initialized():
    mock_pool = MagicMock()
    cm = MagicMock()
    conn = MagicMock()
    cm.__enter__.return_value = conn
    mock_pool.connection.return_value = cm

    original_pool = db_pool._pool
    db_pool._pool = mock_pool
    try:
        with get_db_connection() as yielded:
            assert yielded is conn
    finally:
        db_pool._pool = original_pool

    mock_pool.connection.assert_called_once()


# ---- Celery signal handler tests ----


def test_worker_init_and_shutdown_call_db_pool(monkeypatch):
    """Calling _worker_init / _worker_shutdown should invoke db_pool.startup/shutdown."""
    from app.core.database import db_pool as db_pool_module

    called = {"startup": False, "shutdown": False}

    def patched_startup():
        called["startup"] = True

    def patched_shutdown():
        called["shutdown"] = True

    monkeypatch.setattr(db_pool_module, "startup", patched_startup)
    monkeypatch.setattr(db_pool_module, "shutdown", patched_shutdown)

    _worker_init()
    assert called["startup"], "worker_init should call db_pool.startup()"

    _worker_shutdown()
    assert called["shutdown"], "worker_shutdown should call db_pool.shutdown()"


# ---- Redis lock tests ----


def test_acquire_lock_first_acquires_and_returns_token():
    fake = FakeRedis()
    acquired, token = acquire_lock(fake, "test-key")
    assert acquired is True
    assert isinstance(token, str) and len(token) > 0
    assert "test-key" in fake.store


def test_acquire_lock_second_call_fails():
    fake = FakeRedis()
    acquired1, _ = acquire_lock(fake, "test-key")
    assert acquired1 is True
    acquired2, _ = acquire_lock(fake, "test-key")
    assert acquired2 is False


def test_release_lock_only_removes_own_token():
    fake = FakeRedis()
    acquired, token = acquire_lock(fake, "test-key")
    assert acquired is True

    # Release with our token → should delete
    release_lock(fake, "test-key", token)
    assert "test-key" not in fake.store

    # Re-acquire → should succeed (lock is free again)
    acquired, token = acquire_lock(fake, "test-key")
    assert acquired is True

    # Release with wrong token → should NOT delete
    release_lock(fake, "test-key", "wrong-token")
    assert "test-key" in fake.store

    # Acquire again → should fail (lock still held)
    acquired, _ = acquire_lock(fake, "test-key")
    assert acquired is False


# ---- Lock key format tests ----


def test_enqueue_lock_key_format_resumes():
    from app.workers.tasks.resumes import _enqueue_lock_key

    key = _enqueue_lock_key("resume-123")
    assert key == "jobmate:enqueue:app.workers.tasks.resumes.parse_resume:resume-123"


def test_enqueue_lock_key_format_discovery():
    from app.workers.tasks.discovery import _enqueue_lock_key

    key = _enqueue_lock_key("run-123")
    assert key == "jobmate:enqueue:app.workers.tasks.discovery.run_job_discovery:run-123"


def test_recovery_lock_key_format():
    from app.workers.tasks.resumes import _RECOVERY_LOCK_KEY

    assert _RECOVERY_LOCK_KEY == "jobmate:lock:recover_resume_parsing_jobs"


# ---- Enqueue redis integration tests ----


def _enable_redis(monkeypatch):
    """Make settings.redis_url non-None and patch Redis.from_url to FakeRedis."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "redis_url", "redis://localhost:6379/0")
    monkeypatch.setattr("app.workers.tasks.resumes.redis.Redis.from_url", lambda url: FakeRedis())
    monkeypatch.setattr("app.workers.tasks.discovery.redis.Redis.from_url", lambda url: FakeRedis())


def test_enqueue_resume_parse_lock_acquired_and_delay_called(monkeypatch):
    _enable_redis(monkeypatch)
    fake = FakeRedis()
    monkeypatch.setattr("app.workers.tasks.resumes.redis.Redis.from_url", lambda url: fake)

    with patch("app.workers.tasks.resumes.parse_resume_task.delay") as mock_delay:
        result = enqueue_resume_parse("resume-1")

    assert result is True
    mock_delay.assert_called_once_with("resume-1")
    # Key should have been set into the fake redis store
    assert any(k.startswith("jobmate:enqueue:") for k in fake.store)


def test_enqueue_resume_parse_lock_held_returns_true(monkeypatch):
    _enable_redis(monkeypatch)
    fake = FakeRedis()
    key = "jobmate:enqueue:app.workers.tasks.resumes.parse_resume:resume-1"
    fake.store[key] = "some-token"
    monkeypatch.setattr("app.workers.tasks.resumes.redis.Redis.from_url", lambda url: fake)

    with patch("app.workers.tasks.resumes.parse_resume_task.delay") as mock_delay:
        result = enqueue_resume_parse("resume-1")

    # Lock held → treat as done, delay not called
    assert result is True
    mock_delay.assert_not_called()


def test_enqueue_resume_parse_publish_failure_releases_lock(monkeypatch):
    _enable_redis(monkeypatch)
    fake = FakeRedis()
    # key should not be pre-set: the function acquires it, publish fails, it gets released
    key = "jobmate:enqueue:app.workers.tasks.resumes.parse_resume:resume-1"
    monkeypatch.setattr("app.workers.tasks.resumes.redis.Redis.from_url", lambda url: fake)

    with patch(
        "app.workers.tasks.resumes.parse_resume_task.delay",
        side_effect=RuntimeError("broker down"),
    ):
        result = enqueue_resume_parse("resume-1")

    assert result is False
    # Lock released on publish failure
    assert key not in fake.store


def test_enqueue_job_discovery_lock_acquired_and_delay_called(monkeypatch):
    _enable_redis(monkeypatch)
    fake = FakeRedis()
    monkeypatch.setattr("app.workers.tasks.discovery.redis.Redis.from_url", lambda url: fake)

    with patch("app.workers.tasks.discovery.run_job_discovery_task.delay") as mock_delay:
        result = enqueue_job_discovery("run-1")

    assert result is True
    mock_delay.assert_called_once_with("run-1")
    assert any(k.startswith("jobmate:enqueue:") for k in fake.store)


def test_enqueue_job_discovery_lock_held_returns_true(monkeypatch):
    _enable_redis(monkeypatch)
    fake = FakeRedis()
    key = "jobmate:enqueue:app.workers.tasks.discovery.run_job_discovery:run-1"
    fake.store[key] = "some-token"
    monkeypatch.setattr("app.workers.tasks.discovery.redis.Redis.from_url", lambda url: fake)

    with patch("app.workers.tasks.discovery.run_job_discovery_task.delay") as mock_delay:
        result = enqueue_job_discovery("run-1")

    assert result is True
    mock_delay.assert_not_called()


def test_enqueue_job_discovery_publish_failure_releases_lock(monkeypatch):
    _enable_redis(monkeypatch)
    fake = FakeRedis()
    key = "jobmate:enqueue:app.workers.tasks.discovery.run_job_discovery:run-1"
    # key should not be pre-set: the function acquires it, publish fails, it gets released
    monkeypatch.setattr("app.workers.tasks.discovery.redis.Redis.from_url", lambda url: fake)

    with patch(
        "app.workers.tasks.discovery.run_job_discovery_task.delay",
        side_effect=RuntimeError("broker down"),
    ):
        result = enqueue_job_discovery("run-1")

    assert result is False
    assert key not in fake.store


# ---- Recovery overlap lock tests ----


def test_recovery_result_skips_when_lock_held(monkeypatch):
    _enable_redis(monkeypatch)
    fake = FakeRedis()
    lock_key = "jobmate:lock:recover_resume_parsing_jobs"
    fake.store[lock_key] = str(uuid.uuid4())  # simulate held lock
    monkeypatch.setattr("app.workers.tasks.resumes.redis.Redis.from_url", lambda url: fake)

    result = _recovery_result()
    assert result == {"found": 0, "enqueued": 0, "discovery_found": 0, "discovery_enqueued": 0}


def test_recovery_result_runs_when_lock_free(monkeypatch):
    _enable_redis(monkeypatch)
    from app.modules.resumes.service import resume_service

    fake = FakeRedis()
    monkeypatch.setattr("app.workers.tasks.resumes.redis.Redis.from_url", lambda url: fake)

    with (
        patch.object(resume_service, "recover_incomplete_jobs", return_value=["resume-1"]),
        patch("app.workers.tasks.resumes.enqueue_resume_parse", return_value=True),
        patch("app.workers.tasks.discovery.recover_pending_discovery_runs", return_value=[]),
        patch("app.workers.tasks.discovery.enqueue_job_discovery", return_value=True),
    ):
        result = _recovery_result()

    assert result["found"] == 1
    assert result["enqueued"] == 1


# ---- Already covered by test_job_discovery.py (no code change): autoretry/reset behavior ----


def test_conftest_disables_redis_by_default():
    """Guard: conftest autouse fixture pins redis_url to None."""
    assert _settings.redis_url is None
