"""Tests for the authenticated user stats API."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.middleware import require_auth
from app.main import app
from app.modules.stats.routes import _get_service
from app.modules.stats.service import StatsService

USER_ID = "11111111-1111-1111-1111-111111111111"
NOW = datetime(2026, 1, 1, tzinfo=UTC)

STATS_ROW = (
    NOW,  # member_since
    3,
    2,
    0,
    1,
    0,  # resumes: total, analyzed, pending, processing, failed
    4,
    2,
    1,
    1,
    65,
    NOW,  # runs: total, completed, failed, active, jobs, last
    40,
    25,
    7,
    0.75,
    0.95,
    NOW,  # matches: total, relevant, high, avg, top, last
    6,
    2,
    2,
    1,
    0,
    1,  # applications: total, saved, applied, interview, rejected, offer
)


def _stats_data(**overrides) -> dict:
    data = {
        "user_id": USER_ID,
        "member_since": NOW,
        "resumes": {"total": 3, "analyzed": 2, "pending": 0, "processing": 1, "failed": 0},
        "discovery": {
            "total_runs": 4,
            "completed_runs": 2,
            "failed_runs": 1,
            "active_runs": 1,
            "jobs_discovered": 65,
            "last_run_at": NOW,
        },
        "matches": {
            "total": 40,
            "relevant": 25,
            "high_relevance": 7,
            "average_score": 75,
            "top_score": 95,
            "last_matched_at": NOW,
        },
        "applications": {
            "total": 6,
            "saved": 2,
            "applied": 2,
            "interview": 1,
            "rejected": 0,
            "offer": 1,
        },
    }
    data.update(overrides)
    return data


@pytest.fixture(autouse=True)
def override_auth():
    app.dependency_overrides[require_auth] = lambda: USER_ID
    yield
    app.dependency_overrides.pop(require_auth, None)


@pytest.fixture
def service():
    fake = MagicMock()
    app.dependency_overrides[_get_service] = lambda: fake
    yield fake
    app.dependency_overrides.pop(_get_service, None)


def _client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


def test_stats_requires_authentication(service):
    app.dependency_overrides.pop(require_auth, None)

    response = _client().get("/api/v1/stats")

    assert response.status_code in (401, 403)
    service.get_user_stats.assert_not_called()


def test_stats_returns_aggregates(service):
    service.get_user_stats.return_value = _stats_data()

    response = _client().get("/api/v1/stats")

    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == USER_ID
    assert body["resumes"] == {
        "total": 3,
        "analyzed": 2,
        "pending": 0,
        "processing": 1,
        "failed": 0,
    }
    assert body["discovery"]["jobs_discovered"] == 65
    assert body["matches"]["total"] == 40
    assert body["matches"]["average_score"] == 75
    assert body["applications"]["offer"] == 1
    service.get_user_stats.assert_called_once_with(USER_ID)


def test_stats_not_found(service):
    service.get_user_stats.side_effect = ValueError("User not found")

    assert _client().get("/api/v1/stats").status_code == 404


# ---------------------------------------------------------------------------
# Service/database behavior
# ---------------------------------------------------------------------------


class _FakeCursor:
    def __init__(self, rows: list) -> None:
        self.rows = list(rows)
        self.executed: list[tuple[str, tuple]] = []

    def execute(self, sql: str, params: tuple | None = None) -> None:
        self.executed.append((sql, params or ()))

    def fetchone(self):
        return self.rows.pop(0) if self.rows else None

    def __enter__(self):
        return self

    def __exit__(self, *args) -> bool:
        return False


class _FakeConn:
    def __init__(self, rows: list) -> None:
        self.cursor_obj = _FakeCursor(rows)

    def cursor(self):
        return self.cursor_obj

    def commit(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args) -> bool:
        return False


def _patch_db(rows: list):
    conn = _FakeConn(rows)
    patcher = patch(
        "app.modules.stats.service.get_db_connection",
        MagicMock(return_value=conn),
    )
    return patcher, conn


def test_get_user_stats_maps_row_and_scales_scores():
    patcher, conn = _patch_db([STATS_ROW])

    with patcher:
        result = StatsService().get_user_stats(USER_ID)

    assert result["user_id"] == USER_ID
    assert result["member_since"] == NOW
    assert result["resumes"] == {
        "total": 3,
        "analyzed": 2,
        "pending": 0,
        "processing": 1,
        "failed": 0,
    }
    assert result["discovery"]["jobs_discovered"] == 65
    assert result["discovery"]["last_run_at"] == NOW
    assert result["matches"]["average_score"] == 75
    assert result["matches"]["top_score"] == 95
    assert result["applications"] == {
        "total": 6,
        "saved": 2,
        "applied": 2,
        "interview": 1,
        "rejected": 0,
        "offer": 1,
    }

    sql, params = conn.cursor_obj.executed[0]
    assert "FROM users" in sql
    assert params == (USER_ID, USER_ID, 0.7, 0.9, USER_ID, USER_ID, USER_ID)


def test_get_user_stats_empty_user_has_zero_counters():
    empty_row = (
        NOW,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        None,
        0,    b
        0,
        0,
        None,
        None,
        None,
        0,
        0,
        0,
        0,
        0,
        0,
    )
    patcher, _ = _patch_db([empty_row])

    with patcher:
        result = StatsService().get_user_stats(USER_ID)

    assert result["resumes"]["total"] == 0
    assert result["discovery"]["jobs_discovered"] == 0
    assert result["matches"]["average_score"] is None
    assert result["matches"]["top_score"] is None
    assert result["applications"]["total"] == 0


def test_get_user_stats_missing_user_raises():
    patcher, _ = _patch_db([None])

    with patcher, pytest.raises(ValueError, match="User not found"):
        StatsService().get_user_stats(USER_ID)
