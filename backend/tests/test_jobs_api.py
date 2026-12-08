"""Tests for the authenticated job discovery and matching APIs."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.middleware import require_auth
from app.main import app
from app.modules.jobs.routes import _get_service
from app.modules.jobs.schemas import EmploymentType
from app.modules.jobs.service import JobService, ResumeNotReadyError

USER_ID = "11111111-1111-1111-1111-111111111111"
OTHER_USER_ID = "99999999-9999-9999-9999-999999999999"
RESUME_ID = "22222222-2222-2222-2222-222222222222"
RUN_ID = "33333333-3333-3333-3333-333333333333"
JOB_ID = "44444444-4444-4444-4444-444444444444"
NOW = datetime(2026, 1, 1, tzinfo=UTC)

RUN_ROW = (RUN_ID, RESUME_ID, "PENDING", 0, 0, None, NOW, None, None)
JOB_ROW = (
    JOB_ID,
    "himalayas",
    "h1",
    "Backend Engineer",
    "Acme",
    None,
    "Python role",
    "full_time",
    None,
    None,
    None,
    None,
    "https://example.com/jobs/h1",
    None,
)
MATCH_ROW = (0.82, "Python evidence matches", ["Python"], ["Kubernetes"], "Fits", RESUME_ID, NOW)


def _job_data(**overrides) -> dict:
    data = {
        "id": JOB_ID,
        "provider": "himalayas",
        "external_id": "h1",
        "title": "Backend Engineer",
        "company": "Acme",
        "location": None,
        "description": "Python role",
        "employment_type": "full_time",
        "salary_min": None,
        "salary_max": None,
        "currency": None,
        "salary_period": None,
        "application_url": "https://example.com/jobs/h1",
        "posted_at": None,
    }
    data.update(overrides)
    return data


def _match_data(**overrides) -> dict:
    data = {
        "job_id": JOB_ID,
        "relevance_score": 82,
        "explanation": "Python evidence matches",
        "matching_skills": ["Python"],
        "missing_skills": ["Kubernetes"],
        "experience_assessment": "Fits",
        "resume_id": RESUME_ID,
        "matched_at": NOW,
    }
    data.update(overrides)
    return data


def _run_data(**overrides) -> dict:
    data = {
        "id": RUN_ID,
        "resume_id": RESUME_ID,
        "status": "PENDING",
        "jobs_found": 0,
        "matches_created": 0,
        "error": None,
        "created_at": NOW,
        "started_at": None,
        "completed_at": None,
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


def test_discover_requires_authentication(service):
    app.dependency_overrides.pop(require_auth, None)

    response = _client().post("/api/v1/jobs/discover", json={"resume_id": RESUME_ID})

    assert response.status_code in (401, 403)
    service.request_discovery.assert_not_called()


def test_all_job_endpoints_require_authentication(service):
    app.dependency_overrides.pop(require_auth, None)
    client = _client()

    responses = [
        client.get("/api/v1/jobs/recommended"),
        client.get(f"/api/v1/jobs/{JOB_ID}"),
        client.get(f"/api/v1/jobs/matches/{JOB_ID}"),
        client.get(f"/api/v1/jobs/discovery/{RUN_ID}"),
    ]

    assert all(response.status_code in (401, 403) for response in responses)


def test_discover_creates_run_and_enqueues(service):
    service.request_discovery.return_value = _run_data()

    with patch("app.modules.jobs.routes.enqueue_job_discovery", return_value=True) as enqueue:
        response = _client().post("/api/v1/jobs/discover", json={"resume_id": RESUME_ID})

    assert response.status_code == 202
    assert response.json()["id"] == RUN_ID
    assert response.json()["status"] == "PENDING"
    service.request_discovery.assert_called_once_with(USER_ID, RESUME_ID)
    enqueue.assert_called_once_with(RUN_ID)


def test_discover_returns_existing_active_run(service):
    service.request_discovery.return_value = _run_data(status="PROCESSING")

    with patch("app.modules.jobs.routes.enqueue_job_discovery", return_value=True):
        response = _client().post("/api/v1/jobs/discover", json={"resume_id": RESUME_ID})

    assert response.status_code == 202
    assert response.json()["id"] == RUN_ID
    assert response.json()["status"] == "PROCESSING"


def test_discover_rejects_unparsed_resume(service):
    service.request_discovery.side_effect = ResumeNotReadyError("Resume parsing is not complete")

    response = _client().post("/api/v1/jobs/discover", json={"resume_id": RESUME_ID})

    assert response.status_code == 409
    assert response.json()["detail"] == "Resume parsing is not complete"


def test_discover_hides_foreign_resume(service):
    service.request_discovery.side_effect = ValueError("Resume not found or access denied")

    response = _client().post("/api/v1/jobs/discover", json={"resume_id": RESUME_ID})

    assert response.status_code == 404


def test_discover_rejects_invalid_resume_id(service):
    response = _client().post("/api/v1/jobs/discover", json={"resume_id": "not-a-uuid"})

    assert response.status_code == 422
    service.request_discovery.assert_not_called()


def test_discovery_run_status_success(service):
    service.get_discovery_run.return_value = _run_data(
        status="COMPLETED",
        jobs_found=12,
        matches_created=10,
        completed_at=NOW,
    )

    response = _client().get(f"/api/v1/jobs/discovery/{RUN_ID}")

    assert response.status_code == 200
    body = response.json()
    assert body["jobs_found"] == 12
    assert body["matches_created"] == 10
    service.get_discovery_run.assert_called_once_with(USER_ID, RUN_ID)


def test_discovery_run_hides_other_users_run(service):
    service.get_discovery_run.side_effect = ValueError("Discovery run not found")

    response = _client().get(f"/api/v1/jobs/discovery/{RUN_ID}")

    assert response.status_code == 404


def test_recommended_jobs_returns_pagination_and_filters(service):
    service.list_recommended.return_value = {
        "items": [{**_job_data(), "match": _match_data()}],
        "total": 1,
        "limit": 5,
        "offset": 10,
    }

    response = _client().get(
        "/api/v1/jobs/recommended",
        params={
            "limit": 5,
            "offset": 10,
            "employment_type": "full_time",
            "min_relevance": 70,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["match"]["relevance_score"] == 82
    assert body["items"][0]["match"]["matching_skills"] == ["Python"]
    assert body["items"][0]["match"]["missing_skills"] == ["Kubernetes"]
    service.list_recommended.assert_called_once_with(
        USER_ID,
        limit=5,
        offset=10,
        employment_type=EmploymentType.FULL_TIME,
        min_relevance=70,
    )


def test_recommended_jobs_empty_result(service):
    service.list_recommended.return_value = {"items": [], "total": 0, "limit": 20, "offset": 0}

    response = _client().get("/api/v1/jobs/recommended")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"min_relevance": 101},
        {"employment_type": "unknown"},
    ],
)
def test_recommended_jobs_rejects_invalid_filters(service, params):
    response = _client().get("/api/v1/jobs/recommended", params=params)

    assert response.status_code == 422
    service.list_recommended.assert_not_called()


def test_job_detail_includes_user_match(service):
    service.get_job.return_value = {**_job_data(), "match": _match_data()}

    response = _client().get(f"/api/v1/jobs/{JOB_ID}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == JOB_ID
    assert body["match"]["relevance_score"] == 82
    service.get_job.assert_called_once_with(USER_ID, JOB_ID)


def test_job_detail_without_match(service):
    service.get_job.return_value = {**_job_data(), "match": None}

    response = _client().get(f"/api/v1/jobs/{JOB_ID}")

    assert response.status_code == 200
    assert response.json()["match"] is None


def test_job_detail_rejects_invalid_uuid(service):
    response = _client().get("/api/v1/jobs/not-a-uuid")

    assert response.status_code == 422
    service.get_job.assert_not_called()


def test_job_detail_not_found(service):
    service.get_job.side_effect = ValueError("Job not found")

    assert _client().get(f"/api/v1/jobs/{JOB_ID}").status_code == 404


def test_match_details_are_user_scoped(service):
    service.get_match.return_value = _match_data()

    response = _client().get(f"/api/v1/jobs/matches/{JOB_ID}")

    assert response.status_code == 200
    assert response.json()["relevance_score"] == 82
    service.get_match.assert_called_once_with(USER_ID, JOB_ID)


def test_other_users_match_is_hidden(service):
    service.get_match.side_effect = ValueError("Match not found")

    response = _client().get(f"/api/v1/jobs/matches/{JOB_ID}")

    assert response.status_code == 404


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

    def fetchall(self):
        rows, self.rows = self.rows, []
        return rows

    def __enter__(self):
        return self

    def __exit__(self, *args) -> bool:
        return False


class _FakeConn:
    def __init__(self, rows: list) -> None:
        self.cursor_obj = _FakeCursor(rows)
        self.commits = 0

    def cursor(self):
        return self.cursor_obj

    def commit(self) -> None:
        self.commits += 1

    def __enter__(self):
        return self

    def __exit__(self, *args) -> bool:
        return False


def _patch_db(batches: list):
    conns = [_FakeConn(batch) for batch in batches]
    return patch(
        "app.modules.jobs.service.get_db_connection",
        MagicMock(side_effect=conns),
    ), conns


def _sql_for(conns, fragment: str) -> tuple[str, tuple]:
    for conn in conns:
        for sql, params in conn.cursor_obj.executed:
            if fragment in sql:
                return sql, params
    raise AssertionError(f"no executed SQL containing {fragment!r}")


def test_request_discovery_creates_run_for_completed_resume():
    patcher, conns = _patch_db([[("COMPLETED",), None, RUN_ROW]])

    with patcher.start():
        result = JobService().request_discovery(USER_ID, RESUME_ID)

    assert result["id"] == RUN_ID
    assert result["status"] == "PENDING"
    insert_sql, insert_params = _sql_for(conns, "INSERT INTO job_discovery_runs")
    assert "NOT EXISTS" in insert_sql
    assert insert_params == (USER_ID, RESUME_ID, "PENDING", RESUME_ID, "PENDING", "PROCESSING")
    assert conns[0].commits == 1


def test_request_discovery_returns_existing_active_run_without_insert():
    patcher, conns = _patch_db([[("COMPLETED",), RUN_ROW]])

    with patcher.start():
        result = JobService().request_discovery(USER_ID, RESUME_ID)

    assert result["id"] == RUN_ID
    assert "INSERT INTO job_discovery_runs" not in conns[0].cursor_obj.executed[0][0]
    assert len(conns[0].cursor_obj.executed) == 2


def test_request_discovery_rejects_unparsed_resume():
    patcher, _ = _patch_db([[("PENDING",)]])

    with patcher.start(), pytest.raises(ResumeNotReadyError):
        JobService().request_discovery(USER_ID, RESUME_ID)


def test_request_discovery_rejects_missing_or_foreign_resume():
    patcher, _ = _patch_db([[None]])

    with patcher.start(), pytest.raises(ValueError, match="not found"):
        JobService().request_discovery(OTHER_USER_ID, RESUME_ID)


def test_recommended_query_filters_and_paginates():
    patcher, conns = _patch_db([[(1,), (*JOB_ROW, *MATCH_ROW)]])

    with patcher.start():
        result = JobService().list_recommended(
            USER_ID,
            limit=5,
            offset=10,
            employment_type=EmploymentType.FULL_TIME,
            min_relevance=70,
        )

    assert result["total"] == 1
    assert result["items"][0]["match"]["job_id"] == JOB_ID
    page_sql, page_params = _sql_for(conns, "ORDER BY m.relevance_score DESC")
    assert "j.employment_type = %s" in page_sql
    assert "m.relevance_score >= %s" in page_sql
    assert page_params == (USER_ID, "full_time", 0.7, 5, 10)


def test_get_job_joins_only_the_callers_match():
    patcher, conns = _patch_db([[(*JOB_ROW, *MATCH_ROW)]])

    with patcher.start():
        result = JobService().get_job(USER_ID, JOB_ID)

    assert result["match"]["relevance_score"] == 82
    _, params = _sql_for(conns, "LEFT JOIN job_matches")
    assert params == (USER_ID, JOB_ID)


def test_get_job_without_match():
    patcher, _ = _patch_db([[(*JOB_ROW, *([None] * 7))]])

    with patcher.start():
        result = JobService().get_job(USER_ID, JOB_ID)

    assert result["match"] is None


def test_get_match_is_filtered_by_user():
    patcher, conns = _patch_db([[(JOB_ID, *MATCH_ROW)]])

    with patcher.start():
        result = JobService().get_match(OTHER_USER_ID, JOB_ID)

    assert result["matching_skills"] == ["Python"]
    _, params = _sql_for(conns, "FROM job_matches")
    assert params == (OTHER_USER_ID, JOB_ID)


def test_get_match_missing_raises():
    patcher, _ = _patch_db([[]])

    with patcher.start(), pytest.raises(ValueError, match="Match not found"):
        JobService().get_match(USER_ID, JOB_ID)
