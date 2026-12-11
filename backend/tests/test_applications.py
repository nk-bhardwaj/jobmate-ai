"""Tests for application tracking: routes and service ownership rules.

No live database: ``get_db_connection`` is patched with a fake cursor, and the
route tests override authentication and the application service.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.middleware import require_auth
from app.main import app
from app.modules.applications.routes import _get_service
from app.modules.applications.schemas import ApplicationCreate, ApplicationUpdate
from app.modules.applications.service import (
    ApplicationNotFoundError,
    ApplicationService,
    DuplicateApplicationError,
    JobNotFoundError,
)

USER_ID = "11111111-1111-1111-1111-111111111111"
JOB_ID = "33333333-3333-3333-3333-333333333333"
APP_ID = "44444444-4444-4444-4444-444444444444"
NOW = datetime(2026, 1, 1, tzinfo=UTC)
JOB_URL = "https://example.com/jobs/42"

ROW = (
    APP_ID,
    "APPLIED",
    date(2026, 1, 2),
    "Followed up",
    JOB_URL,
    NOW,
    NOW,
    JOB_ID,
    "Backend Engineer",
    "Acme",
    "Remote",
    "full_time",
    JOB_URL,
    NOW,
)


def _application_data(**overrides) -> dict:
    data = {
        "id": APP_ID,
        "status": "APPLIED",
        "applied_at": "2026-01-02",
        "notes": "Followed up",
        "application_url": JOB_URL,
        "created_at": NOW,
        "updated_at": NOW,
        "job": {
            "id": JOB_ID,
            "title": "Backend Engineer",
            "company": "Acme",
            "location": "Remote",
            "employment_type": "full_time",
            "application_url": JOB_URL,
            "posted_at": NOW,
        },
    }
    data.update(overrides)
    return data


class _FakeCursor:
    def __init__(self, rows: list | None = None, *, rows_by_sql: dict | None = None) -> None:
        self.rows = list(rows or [])
        self.rows_by_sql = rows_by_sql or {}
        self.executed: list[tuple[str, tuple]] = []
        self.rowcount = 0

    def execute(self, sql: str, params: tuple | None = None) -> None:
        self.executed.append((sql, params or ()))
        if self.rows and "DELETE FROM applications" in sql:
            self.rowcount = 1

    def fetchone(self):
        return self.rows.pop(0) if self.rows else None

    def fetchall(self):
        rows, self.rows = self.rows, []
        for fragment, mapped in self.rows_by_sql.items():
            if fragment in self.executed[-1][0]:
                return mapped
        return rows

    def __enter__(self):
        return self

    def __exit__(self, *args) -> bool:
        return False


class _FakeConn:
    def __init__(self, cursor: _FakeCursor) -> None:
        self.cursor_obj = cursor

    def cursor(self):
        return self.cursor_obj

    def commit(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args) -> bool:
        return False


def _patch_db(cursor: _FakeCursor):
    return patch(
        "app.modules.applications.service.get_db_connection",
        MagicMock(return_value=_FakeConn(cursor)),
    )


# --- routes ------------------------------------------------------------------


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


def test_list_requires_authentication(service):
    app.dependency_overrides.pop(require_auth, None)

    assert _client().get("/api/v1/applications").status_code in (401, 403)


def test_list_returns_items_and_stats(service):
    service.list_applications.return_value = {
        "items": [_application_data()],
        "total": 1,
        "stats": {"SAVED": 0, "APPLIED": 1},
    }

    response = _client().get("/api/v1/applications")

    assert response.status_code == 200
    assert response.json()["items"][0]["job"]["title"] == "Backend Engineer"
    service.list_applications.assert_called_once_with(USER_ID, status=None)


def test_save_job_returns_201(service):
    service.create_application.return_value = _application_data()

    response = _client().post(f"/api/v1/applications/jobs/{JOB_ID}", json={})

    assert response.status_code == 201
    assert response.json()["id"] == APP_ID
    args = service.create_application.call_args.args
    assert args[:2] == (USER_ID, JOB_ID)
    assert isinstance(args[2], ApplicationCreate)


def test_save_job_returns_409_on_duplicate(service):
    service.create_application.side_effect = DuplicateApplicationError("already tracked")

    response = _client().post(f"/api/v1/applications/jobs/{JOB_ID}")

    assert response.status_code == 409


def test_save_job_returns_404_for_unknown_job(service):
    service.create_application.side_effect = JobNotFoundError("Job not found")

    response = _client().post(f"/api/v1/applications/jobs/{JOB_ID}")

    assert response.status_code == 404


def test_update_returns_updated_application(service):
    service.update_application.return_value = _application_data(status="OFFER")

    response = _client().patch(f"/api/v1/applications/{APP_ID}", json={"status": "OFFER"})

    assert response.status_code == 200
    assert response.json()["status"] == "OFFER"
    payload = service.update_application.call_args.args[2]
    assert payload.status.value == "OFFER"


def test_update_rejects_unknown_status(service):
    response = _client().patch(f"/api/v1/applications/{APP_ID}", json={"status": "GHOSTED"})

    assert response.status_code == 422
    service.update_application.assert_not_called()


def test_update_returns_404_when_not_owned(service):
    service.update_application.side_effect = ApplicationNotFoundError("not found")

    response = _client().patch(f"/api/v1/applications/{APP_ID}", json={"notes": "x"})

    assert response.status_code == 404


def test_delete_returns_204(service):
    response = _client().delete(f"/api/v1/applications/{APP_ID}")

    assert response.status_code == 204
    service.delete_application.assert_called_once_with(USER_ID, APP_ID)


# --- service -----------------------------------------------------------------


def test_list_scopes_every_query_to_the_user():
    cursor = _FakeCursor(
        [], rows_by_sql={"FROM applications a": [ROW], "GROUP BY status": [("APPLIED", 1)]}
    )

    with _patch_db(cursor):
        result = ApplicationService().list_applications(USER_ID)

    items_sql, items_params = cursor.executed[0]
    assert "a.user_id = %s" in items_sql
    assert items_params == (USER_ID,)
    _counts_sql, counts_params = cursor.executed[1]
    assert counts_params == (USER_ID,)
    assert result["total"] == 1
    assert result["stats"]["APPLIED"] == 1
    assert result["stats"]["SAVED"] == 0
    assert result["stats"]["total"] == 1


def test_get_application_returns_404_for_another_users_record():
    cursor = _FakeCursor([None])

    with _patch_db(cursor), pytest.raises(ApplicationNotFoundError):
        ApplicationService().get_application(USER_ID, APP_ID)

    sql, params = cursor.executed[0]
    assert "a.user_id = %s" in sql
    assert params == (APP_ID, USER_ID)


def test_create_defaults_application_url_from_job():
    cursor = _FakeCursor([(JOB_URL,), (APP_ID,), ROW])

    with _patch_db(cursor):
        ApplicationService().create_application(USER_ID, JOB_ID, ApplicationCreate())

    insert_sql, insert_params = cursor.executed[1]
    assert "ON CONFLICT (user_id, job_id) DO NOTHING" in insert_sql
    assert insert_params == (USER_ID, JOB_ID, "SAVED", None, None, JOB_URL)


def test_create_never_returns_another_users_duplicate():
    cursor = _FakeCursor([(JOB_URL,), None])

    with _patch_db(cursor), pytest.raises(DuplicateApplicationError):
        ApplicationService().create_application(USER_ID, JOB_ID, ApplicationCreate())


def test_update_only_touches_owned_rows():
    cursor = _FakeCursor([(APP_ID,), ROW])

    with _patch_db(cursor):
        ApplicationService().update_application(
            USER_ID, APP_ID, ApplicationUpdate(status="INTERVIEW", notes="Scheduled")
        )

    sql, params = cursor.executed[0]
    assert "WHERE id = %s AND user_id = %s" in sql
    assert params == ("INTERVIEW", "Scheduled", APP_ID, USER_ID)


def test_delete_reports_missing_record():
    cursor = _FakeCursor([])

    with _patch_db(cursor), pytest.raises(ApplicationNotFoundError):
        ApplicationService().delete_application(USER_ID, APP_ID)


# --- cover letters -----------------------------------------------------------

LETTER_ROW = ("Dear team,\n\nI build reliable APIs.", NOW, None, NOW)


def _add_cover_letter_tests():
    pass


def test_generate_cover_letter_route_returns_draft(service):
    service.generate_cover_letter.return_value = {
        "application_id": APP_ID,
        "content": "Dear team",
        "generated_at": NOW,
        "edited_at": None,
        "updated_at": NOW,
    }

    response = _client().post(f"/api/v1/applications/{APP_ID}/cover-letter/generate")

    assert response.status_code == 200
    assert response.json()["content"] == "Dear team"
    service.generate_cover_letter.assert_called_once_with(USER_ID, APP_ID)


def test_generate_cover_letter_route_maps_ai_failure(service):
    from app.ai.exceptions import AIRequestError

    service.generate_cover_letter.side_effect = AIRequestError("groq down")

    assert _client().post(f"/api/v1/applications/{APP_ID}/cover-letter/generate").status_code == 502


def test_get_cover_letter_route_returns_404_when_not_owned(service):
    service.get_cover_letter.side_effect = ApplicationNotFoundError("not found")

    assert _client().get(f"/api/v1/applications/{APP_ID}/cover-letter").status_code == 404


def test_get_cover_letter_route_returns_null_when_missing(service):
    service.get_cover_letter.return_value = None

    response = _client().get(f"/api/v1/applications/{APP_ID}/cover-letter")

    assert response.status_code == 200
    assert response.json() is None


def test_save_cover_letter_route_saves_content(service):
    service.save_cover_letter.return_value = {
        "application_id": APP_ID,
        "content": "Edited text",
        "generated_at": NOW,
        "edited_at": NOW,
        "updated_at": NOW,
    }

    response = _client().put(
        f"/api/v1/applications/{APP_ID}/cover-letter",
        json={"content": "Edited text"},
    )

    assert response.status_code == 200
    assert response.json()["content"] == "Edited text"
    service.save_cover_letter.assert_called_once_with(USER_ID, APP_ID, "Edited text")


def test_save_cover_letter_rejects_empty_content(service):
    response = _client().put(f"/api/v1/applications/{APP_ID}/cover-letter", json={"content": ""})

    assert response.status_code == 422
    service.save_cover_letter.assert_not_called()


def test_get_cover_letter_scopes_to_the_user():
    cursor = _FakeCursor([(JOB_ID,), LETTER_ROW])

    with _patch_db(cursor):
        result = ApplicationService().get_cover_letter(USER_ID, APP_ID)

    ownership_sql, ownership_params = cursor.executed[0]
    assert "a.user_id = %s" in ownership_sql
    assert ownership_params == (APP_ID, USER_ID)
    assert result is not None
    assert result["content"].startswith("Dear team")


def test_generate_uses_only_owned_job_and_parsed_resume():
    cursor = _FakeCursor(
        [
            ("Backend Engineer", "Acme", None, "full_time", "Build APIs"),
            ({"skills": ["Python"]},),
            None,
        ]
    )

    with (
        _patch_db(cursor),
        patch(
            "app.modules.applications.service.generate_cover_letter",
            return_value="Dear team",
        ) as generate,
        patch.object(
            ApplicationService,
            "get_cover_letter",
            return_value={"content": "Dear team"},
        ),
    ):
        ApplicationService().generate_cover_letter(USER_ID, APP_ID)

    job = generate.call_args.kwargs["job"]
    assert job["title"] == "Backend Engineer"
    assert generate.call_args.kwargs["resume_data"] == {"skills": ["Python"]}
    assert "parse_status = 'COMPLETED'" in cursor.executed[1][0]


def test_generate_requires_a_parsed_resume():
    cursor = _FakeCursor([("Backend Engineer", "Acme", None, "full_time", None), None])

    with _patch_db(cursor), pytest.raises(ValueError, match="parse a resume"):
        ApplicationService().generate_cover_letter(USER_ID, APP_ID)


def test_cover_letter_prompt_forbids_fabrication():
    from app.modules.applications.cover_letter import COVER_LETTER_SYSTEM_PROMPT

    assert "Never invent" in COVER_LETTER_SYSTEM_PROMPT


def test_generate_cover_letter_rejects_empty_resume_evidence():
    from app.modules.applications.cover_letter import generate_cover_letter

    with pytest.raises(ValueError, match="no skills"):
        generate_cover_letter(resume_data={}, job={"title": "Engineer"})
