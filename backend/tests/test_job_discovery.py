"""Tests for job discovery orchestration (service, Celery task, enqueue).

No live database or providers: ``get_db_connection`` is mocked the same way
the repository tests do, providers and the repository are fakes, and the AI
query generation is patched.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest
from psycopg import OperationalError

from app.ai.exceptions import AIRequestError
from app.modules.jobs.discovery_service import (
    JobDiscoveryService,
    ensure_discovery_run_for_resume,
)
from app.modules.jobs.matching import (
    JobMatchEvaluation,
    evaluate_job_match,
    match_jobs_for_discovery_run,
)
from app.modules.jobs.providers.base import JobPage, JobProviderError
from app.modules.jobs.query_generation import (
    GeneratedSearchQueries,
    InsufficientResumeDataError,
)
from app.modules.jobs.repository import JobStorageStats
from app.modules.jobs.schemas import EmploymentType, NormalizedJob
from app.workers.tasks.discovery import (
    DISCOVERY_RUN_TASK,
    enqueue_job_discovery,
    run_job_discovery_task,
)

RUN_ID = "11111111-1111-1111-1111-111111111111"
USER_ID = "22222222-2222-2222-2222-222222222222"
RESUME_ID = "33333333-3333-3333-3333-333333333333"

CLAIM_ROW = (USER_ID, RESUME_ID, 1)
CLAIM_ROW_EXHAUSTED = (USER_ID, RESUME_ID, 3)  # attempts already at the budget
RESUME_ROW = (
    USER_ID,
    {
        "skills": ["Python"],
        "summary": "Backend engineer",
        "experience": [{"title": "Backend Engineer"}],
    },
)
GENERATED = GeneratedSearchQueries(job_titles=["Backend Engineer"], skill_queries=["Python"])


def _job(
    provider: str = "himalayas", external_id: str = "1", title: str = "Backend Engineer"
) -> NormalizedJob:
    return NormalizedJob(
        provider=provider,
        external_id=external_id,
        title=title,
        company="Acme",
        location=None,
        description=None,
        employment_type=EmploymentType.FULL_TIME,
        salary_min=None,
        salary_max=None,
        currency=None,
        salary_period=None,
        application_url=f"https://example.com/{provider}/{external_id}",
        posted_at=None,
        raw={"provider": provider, "id": external_id},
    )


class _FakeCursor:
    def __init__(self, rows: list, execute_error: Exception | None = None) -> None:
        self.rows = list(rows)
        self.execute_error = execute_error
        self.executed: list[tuple[str, tuple]] = []

    def execute(self, sql: str, params: tuple | None = None) -> None:
        if self.execute_error is not None:
            raise self.execute_error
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
    """One get_db_connection() checkout; ``batch`` is either a row list for
    the cursor's fetchone calls or an Exception to raise on execute."""

    def __init__(self, batch) -> None:
        self.execute_error = batch if isinstance(batch, Exception) else None
        rows = [] if isinstance(batch, Exception) else batch
        self.cursor_obj = _FakeCursor(rows, self.execute_error)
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
    """Patch the service's get_db_connection; one _FakeConn per batch, in
    the order connections are opened. Returns (patcher, conns)."""

    conns = [_FakeConn(batch) for batch in batches]
    patcher = patch(
        "app.modules.jobs.discovery_service.get_db_connection",
        MagicMock(side_effect=conns),
    )
    return patcher, conns


def _sql_for(conns: list[_FakeConn], fragment: str) -> tuple[str, tuple]:
    for conn in conns:
        for sql, params in conn.cursor_obj.executed:
            if fragment in sql:
                return sql, params
    raise AssertionError(f"no executed SQL containing {fragment!r}")


class _FakeRepository:
    def __init__(self) -> None:
        self.batches: list[list[NormalizedJob]] = []

    def store_jobs(self, jobs):
        batch = list(jobs)
        self.batches.append(batch)
        return JobStorageStats(inserted=len(batch), updated=0)


class _FakeProvider:
    """Replays a fixed list of JobPage objects, one per call; records every
    call. ``side_effect`` raises on every call instead."""

    def __init__(
        self, name: str, pages: list[JobPage] | None = None, side_effect: Exception | None = None
    ):
        self.name = name
        self.pages = list(pages or [])
        self.side_effect = side_effect
        self.calls: list[tuple[str, dict]] = []

    def search_jobs(self, query: str, **params):
        self.calls.append((query, params))
        if self.side_effect is not None:
            raise self.side_effect
        if self.pages:
            return self.pages.pop(0)
        return JobPage(jobs=[], has_more=False)


def _service(
    providers: list,
    repository: _FakeRepository | None = None,
) -> tuple[JobDiscoveryService, _FakeRepository]:
    repo = repository or _FakeRepository()
    service = JobDiscoveryService(
        providers=providers,
        repository=repo,
        max_queries=4,
        max_pages=3,
        max_jobs_per_provider=60,
        max_attempts=3,
    )
    return service, repo


def _hima_page(jobs: list[NormalizedJob], has_more: bool, total: int = 10) -> JobPage:
    return JobPage(jobs=jobs, total_count=total, has_more=has_more)


def test_run_not_claimable_is_skipped():
    hima = _FakeProvider("himalayas")
    jobicy = _FakeProvider("jobicy")
    service, _ = _service([hima, jobicy])  # claim fetchone -> None

    patcher, conns = _patch_db([[]])
    with patcher.start():
        result = service.run_discovery(RUN_ID)

    assert result is None
    assert hima.calls == []
    assert jobicy.calls == []
    # Only the claim ran: no resume load, no status updates, one commit.
    assert len(conns) == 1
    assert len(conns[0].cursor_obj.executed) == 1
    assert "UPDATE job_discovery_runs" in conns[0].cursor_obj.executed[0][0]
    assert conns[0].commits == 1


def test_full_success_completes_run_and_stores_jobs_from_both_providers():
    hima = _FakeProvider(
        "himalayas",
        pages=[
            _hima_page([_job(external_id="h1"), _job(external_id="h2")], has_more=True),
            _hima_page([_job(external_id="h3")], has_more=False),
        ],
    )
    jobicy = _FakeProvider(
        "jobicy",
        pages=[
            JobPage(jobs=[_job("jobicy", "j1"), _job("jobicy", "j2")], has_more=False),
        ],
    )
    repo = _FakeRepository()
    service, repo = _service([hima, jobicy], repo)

    patcher, conns = _patch_db([[CLAIM_ROW], [RESUME_ROW], [], []])
    with (
        patcher.start(),
        patch("app.modules.jobs.discovery_service.generate_search_queries", return_value=GENERATED),
    ):
        result = service.run_discovery(RUN_ID)

    assert result == {
        "discovery_run_id": RUN_ID,
        "status": "COMPLETED",
        "jobs_found": 5,
    }

    # Himalayas: page-based pagination, one q per phrase (titles first).
    assert hima.calls == [
        ("Backend Engineer", {"page": 1}),
        ("Backend Engineer", {"page": 2}),
        ("Python", {"page": 1}),
    ]
    # Jobicy: cursor-based, no cursor on the first page, no geo invented.
    assert jobicy.calls == [
        ("Backend Engineer", {"cursor": None}),
        ("Python", {"cursor": None}),
    ]

    # Jobs were stored per provider, Himalayas results before Jobicy's.
    assert [j.external_id for j in repo.batches[0]] == ["h1", "h2", "h3"]
    assert [j.external_id for j in repo.batches[1]] == ["j1", "j2"]

    # Final status: COMPLETED with jobs_found, no error, completed_at set.
    _, mark_params = _sql_for(conns, "completed_at = now()")
    assert mark_params == ("COMPLETED", 5, None, RUN_ID)
    # The claim incremented attempts and moved the run to PROCESSING.
    claim_sql, claim_params = conns[0].cursor_obj.executed[0]
    assert claim_params == ("PROCESSING", RUN_ID, "PENDING", "PROCESSING")
    assert "attempts = attempts + 1" in claim_sql


def test_generated_queries_are_persisted_on_the_run():
    hima = _FakeProvider("himalayas")
    jobicy = _FakeProvider("jobicy")
    service, _ = _service([hima, jobicy])

    patcher, conns = _patch_db([[CLAIM_ROW], [RESUME_ROW], [], []])
    with (
        patcher.start(),
        patch("app.modules.jobs.discovery_service.generate_search_queries", return_value=GENERATED),
    ):
        service.run_discovery(RUN_ID)

    _, params = _sql_for(conns, "UPDATE job_discovery_runs SET queries")
    assert params[0].obj == {
        "job_titles": ["Backend Engineer"],
        "skill_queries": ["Python"],
    }
    assert params[1] == RUN_ID


def test_himalayas_pagination_stops_at_max_pages():
    # Every page reports has_more=True: only the max_pages cap (3) stops it.
    hima = _FakeProvider(
        "himalayas",
        pages=[_hima_page([_job(external_id="x")], has_more=True, total=100) for _ in range(10)],
    )
    service, repo = _service([hima])

    with (
        _patch_db([[CLAIM_ROW], [RESUME_ROW], [], []])[0],
        patch(
            "app.modules.jobs.discovery_service.generate_search_queries",
            return_value=GeneratedSearchQueries(job_titles=["Backend Engineer"], skill_queries=[]),
        ),
    ):
        result = service.run_discovery(RUN_ID)

    assert result["status"] == "COMPLETED"
    # has_more stays True: the page cap (3) must stop the loop.
    assert [params for _, params in hima.calls] == [{"page": 1}, {"page": 2}, {"page": 3}]
    assert len(repo.batches[0]) == 3


def test_jobicy_follows_cursor_chain():
    jobicy = _FakeProvider(
        "jobicy",
        pages=[
            JobPage(jobs=[_job("jobicy", "j1")], has_more=True, next_cursor="c1"),
            JobPage(jobs=[_job("jobicy", "j2")], has_more=False, next_cursor=None),
        ],
    )
    service, repo = _service([jobicy])

    with (
        _patch_db([[CLAIM_ROW], [RESUME_ROW], [], []])[0],
        patch(
            "app.modules.jobs.discovery_service.generate_search_queries",
            return_value=GeneratedSearchQueries(job_titles=["Backend Engineer"], skill_queries=[]),
        ),
    ):
        service.run_discovery(RUN_ID)

    assert jobicy.calls == [
        ("Backend Engineer", {"cursor": None}),
        ("Backend Engineer", {"cursor": "c1"}),
    ]
    assert [j.external_id for j in repo.batches[0]] == ["j1", "j2"]


def test_jobicy_stops_at_max_pages_even_when_cursor_remains():
    jobicy = _FakeProvider(
        "jobicy",
        pages=[
            JobPage(jobs=[_job("jobicy", str(i))], has_more=True, next_cursor=f"c{i}")
            for i in range(5)
        ],
    )
    service, _ = _service([jobicy])

    with (
        _patch_db([[CLAIM_ROW], [RESUME_ROW], [], []])[0],
        patch(
            "app.modules.jobs.discovery_service.generate_search_queries",
            return_value=GeneratedSearchQueries(job_titles=["Backend Engineer"], skill_queries=[]),
        ),
    ):
        service.run_discovery(RUN_ID)

    assert [params for _, params in jobicy.calls] == [
        {"cursor": None},
        {"cursor": "c0"},
        {"cursor": "c1"},
    ]


def test_max_jobs_cap_stops_fetching_and_truncates():
    page = [_job(external_id=str(i)) for i in range(40)]
    hima = _FakeProvider(
        "himalayas",
        pages=[_hima_page(list(page), has_more=True, total=1000) for _ in range(5)],
    )
    service, repo = _service([hima])

    with (
        _patch_db([[CLAIM_ROW], [RESUME_ROW], [], []])[0],
        patch(
            "app.modules.jobs.discovery_service.generate_search_queries",
            return_value=GeneratedSearchQueries(job_titles=["Backend Engineer"], skill_queries=[]),
        ),
    ):
        result = service.run_discovery(RUN_ID)

    # Cap is 60: two 40-job pages reach the cap; the third page is never fetched.
    assert result["jobs_found"] == 60
    assert len(hima.calls) == 2
    assert len(repo.batches[0]) == 60


def test_max_queries_caps_provider_queries_with_titles_first():
    queries = GeneratedSearchQueries(
        job_titles=[f"Title {i}" for i in range(1, 6)],
        skill_queries=[f"Skill {i}" for i in range(1, 6)],
    )
    hima = _FakeProvider("himalayas")
    jobicy = _FakeProvider("jobicy")
    service, _ = _service([hima, jobicy])

    with (
        _patch_db([[CLAIM_ROW], [RESUME_ROW], [], []])[0],
        patch("app.modules.jobs.discovery_service.generate_search_queries", return_value=queries),
    ):
        service.run_discovery(RUN_ID)

    # max_queries=4: titles fill the slots, skills are not reached.
    assert [q for q, _ in hima.calls] == ["Title 1", "Title 2", "Title 3", "Title 4"]
    assert [q for q, _ in jobicy.calls] == ["Title 1", "Title 2", "Title 3", "Title 4"]


def test_partial_provider_failure_completes_and_records_error():
    hima = _FakeProvider("himalayas", pages=[_hima_page([_job(external_id="h1")], has_more=False)])
    jobicy = _FakeProvider("jobicy", side_effect=JobProviderError("Jobicy returned HTTP 429"))
    repo = _FakeRepository()
    service, repo = _service([hima, jobicy], repo)

    with (
        _patch_db([[CLAIM_ROW], [RESUME_ROW], [], []])[0],
        patch("app.modules.jobs.discovery_service.generate_search_queries", return_value=GENERATED),
    ):
        result = service.run_discovery(RUN_ID)

    assert result["status"] == "COMPLETED"
    assert result["jobs_found"] == 1
    assert len(repo.batches) == 1  # only Himalayas' jobs were stored


def test_partial_provider_failure_error_payload():
    hima = _FakeProvider("himalayas", pages=[_hima_page([_job(external_id="h1")], has_more=False)])
    jobicy = _FakeProvider("jobicy", side_effect=JobProviderError("Jobicy returned HTTP 429"))
    service, _ = _service([hima, jobicy])

    patcher, conns = _patch_db([[CLAIM_ROW], [RESUME_ROW], [], []])
    with (
        patcher.start(),
        patch("app.modules.jobs.discovery_service.generate_search_queries", return_value=GENERATED),
    ):
        service.run_discovery(RUN_ID)

    _, mark_params = _sql_for(conns, "status = %s,\n                    jobs_found")
    assert mark_params[0] == "COMPLETED"
    assert mark_params[1] == 1
    payload = json.loads(mark_params[2])
    assert payload == {
        "providers": {
            "jobicy": {
                "Backend Engineer": "Jobicy returned HTTP 429",
                "Python": "Jobicy returned HTTP 429",
            }
        }
    }


def test_all_providers_fail_marks_run_failed():
    hima = _FakeProvider("himalayas", side_effect=JobProviderError("himalayas down"))
    jobicy = _FakeProvider("jobicy", side_effect=JobProviderError("jobicy down"))
    repo = _FakeRepository()
    service, repo = _service([hima, jobicy], repo)

    patcher, conns = _patch_db([[CLAIM_ROW], [RESUME_ROW], [], []])
    with (
        patcher.start(),
        patch("app.modules.jobs.discovery_service.generate_search_queries", return_value=GENERATED),
    ):
        result = service.run_discovery(RUN_ID)

    assert result is None
    assert repo.batches == []  # nothing stored

    _, mark_params = _sql_for(conns, "status = %s,\n                    error")
    assert mark_params[0] == "FAILED"
    payload = json.loads(mark_params[1])
    assert payload["message"] == "All providers failed: himalayas, jobicy"
    assert set(payload["providers"]) == {"himalayas", "jobicy"}


def test_no_usable_queries_for_any_provider_fails_run():
    # Only a 1-char phrase: valid for Himalayas' q, invalid for Jobicy's tag.
    # With only the Jobicy provider injected, nothing can be attempted.
    jobicy = _FakeProvider("jobicy")
    service, _ = _service([jobicy])

    patcher, conns = _patch_db([[CLAIM_ROW], [RESUME_ROW], [], []])
    with (
        patcher.start(),
        patch(
            "app.modules.jobs.discovery_service.generate_search_queries",
            return_value=GeneratedSearchQueries(job_titles=["c"], skill_queries=[]),
        ),
    ):
        result = service.run_discovery(RUN_ID)

    assert result is None
    assert jobicy.calls == []
    _, mark_params = _sql_for(conns, "status = %s,\n                    error")
    assert mark_params[0] == "FAILED"
    assert "No usable search queries" in mark_params[1]


def test_insufficient_resume_data_marks_failed_without_retry():
    hima = _FakeProvider("himalayas")
    service, _ = _service([hima])

    patcher, conns = _patch_db([[CLAIM_ROW], [RESUME_ROW], [], []])
    with (
        patcher.start(),
        patch(
            "app.modules.jobs.discovery_service.generate_search_queries",
            side_effect=InsufficientResumeDataError(
                "Resume contains no skills, job titles, or summary"
            ),
        ),
    ):
        result = service.run_discovery(RUN_ID)

    assert result is None
    assert hima.calls == []
    _, mark_params = _sql_for(conns, "status = %s,\n                    error")
    assert mark_params[0] == "FAILED"
    assert mark_params[1].startswith("InsufficientResumeDataError:")
    # No reset-to-PENDING: permanent errors must not be retried.
    for conn in conns:
        for sql, params in conn.cursor_obj.executed:
            assert "started_at = NULL" not in sql or params[0] != "PENDING" or "attempts" in sql


def test_resume_not_found_marks_failed():
    service, _ = _service([_FakeProvider("himalayas")])

    patcher, conns = _patch_db([[CLAIM_ROW], [None], [], []])
    with (
        patcher.start(),
        patch("app.modules.jobs.discovery_service.generate_search_queries", return_value=GENERATED),
    ):
        result = service.run_discovery(RUN_ID)

    assert result is None
    _, mark_params = _sql_for(conns, "status = %s,\n                    error")
    assert "Resume not found or access denied" in mark_params[1]


def test_resume_owned_by_different_user_marks_failed():
    foreign_row = ("99999999-9999-9999-9999-999999999999", RESUME_ROW[1])
    service, _ = _service([_FakeProvider("himalayas")])

    patcher, conns = _patch_db([[CLAIM_ROW], [foreign_row], [], []])
    with (
        patcher.start(),
        patch("app.modules.jobs.discovery_service.generate_search_queries", return_value=GENERATED),
    ):
        result = service.run_discovery(RUN_ID)

    assert result is None
    _, mark_params = _sql_for(conns, "status = %s,\n                    error")
    assert "not owned" in mark_params[1]


def test_resume_without_parsed_data_marks_failed():
    no_parse_row = [(USER_ID, None)]
    service, _ = _service([_FakeProvider("himalayas")])

    patcher, conns = _patch_db([[CLAIM_ROW], no_parse_row, [], []])
    with (
        patcher.start(),
        patch("app.modules.jobs.discovery_service.generate_search_queries", return_value=GENERATED),
    ):
        result = service.run_discovery(RUN_ID)

    assert result is None
    _, mark_params = _sql_for(conns, "status = %s,\n                    error")
    assert "no parsed data" in mark_params[1]


def test_transient_ai_error_resets_run_and_raises_for_retry():
    hima = _FakeProvider("himalayas")
    service, _ = _service([hima])

    patcher, conns = _patch_db([[CLAIM_ROW], [RESUME_ROW], [], [], []])
    with (
        patcher.start(),
        patch(
            "app.modules.jobs.discovery_service.generate_search_queries",
            side_effect=AIRequestError("provider unavailable"),
        ),
        pytest.raises(AIRequestError),
    ):
        service.run_discovery(RUN_ID)

    assert hima.calls == []
    # Run was reset to PENDING so the Celery retry can re-claim it.
    _, reset_params = _sql_for(conns, "started_at = NULL")
    assert reset_params[0] == "PENDING"
    assert reset_params[1] == RUN_ID
    # ...and was not marked FAILED.
    for conn in conns:
        for _sql, params in conn.cursor_obj.executed:
            assert params[0] != "FAILED"


def test_transient_ai_error_marks_failed_after_max_attempts():
    service, _ = _service([_FakeProvider("himalayas")])

    patcher, conns = _patch_db([[CLAIM_ROW_EXHAUSTED], [RESUME_ROW], [], []])
    with (
        patcher.start(),
        patch(
            "app.modules.jobs.discovery_service.generate_search_queries",
            side_effect=AIRequestError("provider unavailable"),
        ),
    ):
        # The claim reports attempts=3, equal to max_attempts: budget
        # exhausted, so the error is recorded permanently, no raise.
        result = service.run_discovery(RUN_ID)

    assert result is None
    _, mark_params = _sql_for(conns, "status = %s,\n                    error")
    assert mark_params[0] == "FAILED"
    assert "Failed after 3 attempt(s)" in mark_params[1]
    # No reset-to-PENDING on the exhausted path.
    for conn in conns:
        for _sql, params in conn.cursor_obj.executed:
            assert params[0] != "PENDING" or "attempts" in _sql


def test_db_operational_error_resets_run_and_raises_for_retry():
    boom = OperationalError("connection lost")
    service, _ = _service([_FakeProvider("himalayas")])

    patcher, conns = _patch_db([[CLAIM_ROW], [RESUME_ROW], boom, []])
    with (
        patcher.start(),
        patch("app.modules.jobs.discovery_service.generate_search_queries", return_value=GENERATED),
        pytest.raises(OperationalError),
    ):
        # The queries-save connection dies mid-run: the service resets the
        # run to PENDING and re-raises for Celery to retry.
        service.run_discovery(RUN_ID)

    assert len(conns) == 4  # claim, resume load, failed queries save, reset
    _, reset_params = _sql_for(conns, "started_at = NULL")
    assert reset_params[0] == "PENDING"
    assert conns[3].commits == 1


def test_claim_sql_uses_atomic_status_guard_with_staleness_window():
    hima = _FakeProvider("himalayas")
    service, _ = _service([hima])

    patcher, conns = _patch_db([[]])
    with patcher.start():
        assert service.run_discovery(RUN_ID) is None

    claim_sql, params = conns[0].cursor_obj.executed[0]
    # Only PENDING, or stale PROCESSING, is claimable: fresh PROCESSING,
    # COMPLETED, and FAILED runs can never be reprocessed.
    assert "UPDATE job_discovery_runs" in claim_sql
    assert "attempts = attempts + 1" in claim_sql
    assert "status = %s" in claim_sql
    assert "interval '15 minutes'" in claim_sql
    assert params == ("PROCESSING", RUN_ID, "PENDING", "PROCESSING")
    assert conns[0].commits == 1


def test_jobicy_filters_tags_violating_documented_constraints():
    queries = GeneratedSearchQueries(
        job_titles=["a", "ok title", "x,y"],
        skill_queries=["s" * 141, "tiny"],  # "tiny" is 4 chars: valid
    )
    jobicy = _FakeProvider("jobicy")
    service, _ = _service([jobicy])

    with (
        _patch_db([[CLAIM_ROW], [RESUME_ROW], [], []])[0],
        patch("app.modules.jobs.discovery_service.generate_search_queries", return_value=queries),
    ):
        service.run_discovery(RUN_ID)

    # 1-char, comma-containing, and >140-char phrases are rejected for Jobicy.
    assert [q for q, _ in jobicy.calls] == ["ok title", "tiny"]


def _patch_matching_db(batches: list):
    conns = [_FakeConn(batch) for batch in batches]
    patcher = patch(
        "app.modules.jobs.matching.get_db_connection",
        MagicMock(side_effect=conns),
    )
    return patcher, conns


def test_task_delegates_to_service():
    with (
        patch(
            "app.modules.jobs.discovery_service.discovery_service.run_discovery",
            return_value={"ok": 1},
        ) as run,
        patch("app.modules.jobs.matching.match_jobs_for_discovery_run") as match,
    ):
        result = run_job_discovery_task(RUN_ID)

    assert result == {"ok": 1}
    run.assert_called_once_with(RUN_ID)
    match.assert_called_once_with(RUN_ID)
    assert run_job_discovery_task.name == DISCOVERY_RUN_TASK


def test_task_skips_matching_when_run_was_not_completed():
    with (
        patch(
            "app.modules.jobs.discovery_service.discovery_service.run_discovery",
            return_value=None,
        ),
        patch("app.modules.jobs.matching.match_jobs_for_discovery_run") as match,
    ):
        assert run_job_discovery_task(RUN_ID) is None

    match.assert_not_called()


def test_enqueue_job_discovery_succeeds(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "redis_url", "redis://localhost:6379/0")
    with patch("app.workers.tasks.discovery.run_job_discovery_task.delay") as delay:
        assert enqueue_job_discovery(RUN_ID) is True

    delay.assert_called_once_with(RUN_ID)


def test_enqueue_job_discovery_without_redis_returns_false():
    # conftest pins settings.redis_url to None.
    with patch("app.workers.tasks.discovery.run_job_discovery_task.delay") as delay:
        assert enqueue_job_discovery(RUN_ID) is False

    delay.assert_not_called()


def test_enqueue_job_discovery_swallows_publish_errors(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "redis_url", "redis://localhost:6379/0")
    with patch(
        "app.workers.tasks.discovery.run_job_discovery_task.delay",
        side_effect=RuntimeError("redis down"),
    ):
        assert enqueue_job_discovery(RUN_ID) is False


def test_ensure_discovery_run_creates_pending_run_for_completed_resume():
    patcher, conns = _patch_db([[(USER_ID, "COMPLETED"), (RUN_ID,)]])

    with patcher.start():
        assert ensure_discovery_run_for_resume(RESUME_ID) == RUN_ID

    sql, params = _sql_for(conns, "INSERT INTO job_discovery_runs")
    assert "NOT EXISTS" in sql
    assert params == (USER_ID, RESUME_ID, "PENDING", RESUME_ID)
    assert conns[0].commits == 1


def test_ensure_discovery_run_skips_non_completed_resume():
    patcher, conns = _patch_db([[(USER_ID, "PENDING")]])

    with patcher.start():
        assert ensure_discovery_run_for_resume(RESUME_ID) is None

    assert len(conns) == 1
    assert len(conns[0].cursor_obj.executed) == 1


def test_ensure_discovery_run_skips_missing_resume():
    patcher, conns = _patch_db([[]])

    with patcher.start():
        assert ensure_discovery_run_for_resume(RESUME_ID) is None

    assert len(conns) == 1
    assert len(conns[0].cursor_obj.executed) == 1


def test_ensure_discovery_run_returns_existing_pending_run():
    # Resume exists and is COMPLETED, the insert hits the NOT EXISTS guard
    # (no row returned), and the fallback SELECT finds a PENDING run.
    patcher, conns = _patch_db([[(USER_ID, "COMPLETED"), None, (RUN_ID,)]])

    with patcher.start():
        assert ensure_discovery_run_for_resume(RESUME_ID) == RUN_ID

    _, params = _sql_for(conns, "SELECT id FROM job_discovery_runs WHERE resume_id")
    assert params == (RESUME_ID, "PENDING")


def test_ensure_discovery_run_ignores_terminal_run():
    patcher, _ = _patch_db([[(USER_ID, "COMPLETED"), None, None]])

    with patcher.start():
        assert ensure_discovery_run_for_resume(RESUME_ID) is None


def test_recover_pending_runs_selects_stale_pending_runs():
    patcher, conns = _patch_db([[(RUN_ID,)]])

    with patcher.start():
        assert JobDiscoveryService().recover_pending_runs() == [RUN_ID]

    sql, params = conns[0].cursor_obj.executed[0]
    assert "status = %s" in sql
    assert "created_at < now() - %s * interval '1 minute'" in sql
    assert params == ("PENDING", 5)


def test_recover_pending_discovery_runs_delegates_to_service():
    from app.workers.tasks.discovery import recover_pending_discovery_runs

    with patch(
        "app.modules.jobs.discovery_service.discovery_service.recover_pending_runs",
        return_value=[RUN_ID],
    ) as recover:
        assert recover_pending_discovery_runs() == [RUN_ID]

    recover.assert_called_once_with()


def test_job_match_evaluation_normalizes_ai_output():
    evaluation = JobMatchEvaluation(
        relevance_score=75,
        matching_skills=["  Python ", "python", 1, "Go"],
        missing_skills="Kubernetes",
        experience_assessment="  Strong   fit ",
        explanation=None,
    )

    assert evaluation.matching_skills == ["Python", "Go"]
    assert evaluation.missing_skills == []
    assert evaluation.experience_assessment == "Strong fit"
    assert evaluation.explanation == ""


def test_job_match_evaluation_rejects_out_of_range_score():
    with pytest.raises(ValueError):
        JobMatchEvaluation(relevance_score=101)


def test_evaluate_job_match_delegates_to_shared_ai_client():
    expected = JobMatchEvaluation(
        relevance_score=80,
        matching_skills=["Python"],
        missing_skills=["Kubernetes"],
        experience_assessment="Fits",
        explanation="Python evidence matches",
    )
    job = {"id": RUN_ID, "title": "Backend Engineer", "description": "Python role"}

    with patch(
        "app.modules.jobs.matching.ai_client.generate_structured",
        return_value=expected,
    ) as generate:
        result = evaluate_job_match({"summary": "Backend engineer", "skills": ["Python"]}, job)

    assert result is expected
    prompt, response_model = generate.call_args.args
    assert response_model is JobMatchEvaluation
    assert "Backend Engineer" in prompt
    assert "Python" in prompt
    assert generate.call_args.kwargs["temperature"] == 0.0


def test_match_jobs_for_discovery_run_writes_matches_and_updates_run():
    from app.core.config import settings

    job_row = (
        RUN_ID,
        "Backend Engineer",
        "Acme",
        None,
        "Python role",
        "full_time",
        None,
        None,
        None,
        None,
    )
    evaluation = JobMatchEvaluation(
        relevance_score=82,
        matching_skills=["Python"],
        missing_skills=["Kubernetes"],
        experience_assessment="Fits",
        explanation="Python evidence matches",
    )
    patcher, conns = _patch_matching_db(
        [
            [(USER_ID, RESUME_ID, "2026-01-01")],
            [({"summary": "Backend engineer", "skills": ["Python"]}, "2026-01-02")],
            [job_row],
            [],
            [],
        ]
    )

    with (
        patcher.start(),
        patch("app.modules.jobs.matching.evaluate_job_match", return_value=evaluation),
    ):
        assert match_jobs_for_discovery_run(RUN_ID) == 1

    select_sql, select_params = _sql_for(conns, "FROM jobs j")
    assert "NOT EXISTS" in select_sql
    assert "m.resume_id IS NOT DISTINCT FROM %s" in select_sql
    assert select_params == (
        "2026-01-01",
        USER_ID,
        RESUME_ID,
        "2026-01-02",
        settings.matching_batch_size,
    )

    _, save_params = _sql_for(conns, "INSERT INTO job_matches")
    assert save_params[0:5] == (
        USER_ID,
        RUN_ID,
        RESUME_ID,
        0.82,
        "Python evidence matches",
    )
    assert save_params[5].obj == ["Python"]
    assert save_params[6].obj == ["Kubernetes"]
    assert save_params[7] == "Fits"

    _, update_params = _sql_for(conns, "matches_created = matches_created +")
    assert update_params == (1, RUN_ID)


def test_match_jobs_skips_individual_failures_and_keeps_successes():
    job_rows = [
        (RUN_ID, "Job A", "Acme", None, "desc", "full_time", None, None, None, None),
        (USER_ID, "Job B", "Acme", None, "desc", "full_time", None, None, None, None),
    ]
    good = JobMatchEvaluation(relevance_score=70, explanation="ok")
    patcher, conns = _patch_matching_db(
        [
            [(USER_ID, RESUME_ID, "2026-01-01")],
            [({"summary": "Backend engineer"}, "2026-01-02")],
            job_rows,
            [],
            [],
        ]
    )

    with (
        patcher.start(),
        patch(
            "app.modules.jobs.matching.evaluate_job_match",
            side_effect=[good, AIRequestError("bad response")],
        ),
    ):
        assert match_jobs_for_discovery_run(RUN_ID) == 1

    _, update_params = _sql_for(conns, "matches_created = matches_created +")
    assert update_params == (1, RUN_ID)


def test_match_jobs_returns_zero_without_a_resume():
    patcher, conns = _patch_matching_db([[(USER_ID, None, "2026-01-01")]])

    with patcher.start():
        assert match_jobs_for_discovery_run(RUN_ID) == 0

    assert len(conns) == 1
