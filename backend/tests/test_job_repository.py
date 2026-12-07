from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

from psycopg.types.json import Jsonb

from app.modules.jobs.repository import _UPSERT_QUERY, JobRepository, _job_params
from app.modules.jobs.schemas import EmploymentType, NormalizedJob, SalaryPeriod


def _job(provider="himalayas", external_id="job-1", **overrides):
    data = {
        "provider": provider,
        "external_id": external_id,
        "title": "Backend Engineer",
        "company": "Acme",
        "location": "Remote",
        "description": "Build APIs",
        "employment_type": EmploymentType.FULL_TIME,
        "salary_min": 60000,
        "salary_max": 80000,
        "currency": "USD",
        "salary_period": SalaryPeriod.YEAR,
        "application_url": "https://provider.example/apply/job-1",
        "posted_at": datetime(2026, 12, 1, tzinfo=UTC),
        "raw": {"id": external_id},
    }
    data.update(overrides)
    return NormalizedJob(**data)


def _fake_db(inserted_flags: list[bool]):
    """Build a mock get_db_connection whose cursor returns given xmax flags.

    Each ``fetchone`` returns ``(row_id, inserted)`` where ``inserted``
    mirrors ``RETURNING (xmax = 0)``.
    """

    cursor = MagicMock()
    cursor.execute.return_value = None
    cursor.fetchone.side_effect = [(idx, flag) for idx, flag in enumerate(inserted_flags, start=1)]

    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cursor
    conn.cursor.return_value.__exit__.return_value = False

    return conn, cursor


def test_upsert_query_uses_dedup_key_and_xmax():
    assert "ON CONFLICT (provider, external_id) DO UPDATE" in _UPSERT_QUERY
    assert "RETURNING id, (xmax = 0) AS inserted" in _UPSERT_QUERY
    # first_seen_at must never be overwritten on the update path.
    assert "first_seen_at" not in _UPSERT_QUERY.split("DO UPDATE SET")[1]
    # last_seen_at must refresh on every fetch.
    assert "last_seen_at = now()" in _UPSERT_QUERY
    # raw must always be replaced with the latest payload.
    assert "raw = EXCLUDED.raw" in _UPSERT_QUERY


def test_store_job_inserts_new_record():
    repo = JobRepository()
    conn, cursor = _fake_db([True])

    with patch("app.modules.jobs.repository.get_db_connection") as gdc:
        gdc.return_value.__enter__.return_value = conn
        gdc.return_value.__exit__.return_value = False
        stats = repo.store_job(_job())

    assert stats.inserted == 1
    assert stats.updated == 0
    assert stats.skipped == 0
    cursor.execute.assert_called_once()
    conn.commit.assert_called_once()


def test_store_job_updates_existing_record():
    repo = JobRepository()
    conn, _cursor = _fake_db([False])

    with patch("app.modules.jobs.repository.get_db_connection") as gdc:
        gdc.return_value.__enter__.return_value = conn
        gdc.return_value.__exit__.return_value = False
        stats = repo.store_job(_job())

    assert stats.inserted == 0
    assert stats.updated == 1
    conn.commit.assert_called_once()


def test_store_jobs_mixed_batch():
    repo = JobRepository()
    conn, cursor = _fake_db([True, False, True])

    jobs = [
        _job(external_id="a"),
        _job(external_id="b"),
        _job(external_id="c"),
    ]

    with patch("app.modules.jobs.repository.get_db_connection") as gdc:
        gdc.return_value.__enter__.return_value = conn
        gdc.return_value.__exit__.return_value = False
        stats = repo.store_jobs(jobs)

    assert stats.inserted == 2
    assert stats.updated == 1
    assert stats.skipped == 0
    assert cursor.execute.call_count == 3
    conn.commit.assert_called_once()


def test_store_jobs_dedupes_within_batch():
    repo = JobRepository()
    conn, cursor = _fake_db([True])  # only one row actually stored

    jobs = [
        _job(external_id="dup"),
        _job(external_id="dup"),
        _job(external_id="dup"),
    ]

    with patch("app.modules.jobs.repository.get_db_connection") as gdc:
        gdc.return_value.__enter__.return_value = conn
        gdc.return_value.__exit__.return_value = False
        stats = repo.store_jobs(jobs)

    assert stats.inserted == 1
    assert stats.updated == 0
    assert stats.skipped == 2
    assert cursor.execute.call_count == 1


def test_store_jobs_empty_batch_opens_no_connection():
    repo = JobRepository()

    with patch("app.modules.jobs.repository.get_db_connection") as gdc:
        stats = repo.store_jobs([])

    assert stats.inserted == 0
    assert stats.updated == 0
    assert stats.skipped == 0
    gdc.assert_not_called()


def test_job_params_maps_enums_and_wraps_raw():
    params = _job_params(_job())

    assert params["provider"] == "himalayas"
    assert params["external_id"] == "job-1"
    assert params["title"] == "Backend Engineer"
    assert params["employment_type"] == "full_time"
    assert params["salary_period"] == "year"
    assert params["salary_min"] == 60000
    assert params["posted_at"] == datetime(2026, 12, 1, tzinfo=UTC)
    assert isinstance(params["raw"], Jsonb)


def test_job_params_serializes_none_when_period_absent():
    params = _job_params(_job(salary_min=None, salary_max=None, salary_period=None))

    assert params["salary_min"] is None
    assert params["salary_max"] is None
    assert params["salary_period"] is None
