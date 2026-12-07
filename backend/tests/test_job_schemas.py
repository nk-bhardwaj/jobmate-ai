import pytest
from pydantic import ValidationError

from app.modules.jobs.schemas import (
    DiscoveryStatus,
    EmploymentType,
    NormalizedJob,
    SalaryPeriod,
)


def _job_data(**overrides):
    data = {
        "provider": "himalayas",
        "external_id": "job-123",
        "title": "Backend Engineer",
        "company": "Acme",
        "location": "Remote",
        "description": "Build APIs",
        "application_url": "https://provider.example/apply/job-123",
        "raw": {"original": {"id": "job-123"}},
    }
    data.update(overrides)
    return data


def test_normalized_job_valid_defaults():
    job = NormalizedJob(**_job_data())

    assert job.employment_type is EmploymentType.OTHER
    assert job.salary_min is None
    assert job.raw == {"original": {"id": "job-123"}}


def test_normalized_job_stores_salary():
    job = NormalizedJob(
        **_job_data(
            salary_min=60000,
            salary_max=80000,
            currency="USD",
            salary_period="year",
        )
    )

    assert job.salary_min == 60000
    assert job.salary_max == 80000
    assert job.salary_period is SalaryPeriod.YEAR


def test_normalized_job_rejects_inverted_salary():
    with pytest.raises(ValidationError, match="salary_min must not exceed salary_max"):
        NormalizedJob(**_job_data(salary_min=90000, salary_max=60000, salary_period="year"))


def test_normalized_job_requires_salary_period_with_values():
    with pytest.raises(ValidationError, match="salary_period is required"):
        NormalizedJob(**_job_data(salary_min=60000, currency="USD"))


def test_normalized_job_requires_core_fields():
    for field in ("provider", "external_id", "title", "application_url"):
        data = _job_data()
        del data[field]
        with pytest.raises(ValidationError):
            NormalizedJob(**data)


def test_normalized_job_ignores_unknown_fields():
    job = NormalizedJob(**_job_data(extra_provider_field="ignored"))

    assert not hasattr(job, "extra_provider_field")


def test_discovery_status_values():
    assert {status.value for status in DiscoveryStatus} == {
        "PENDING",
        "PROCESSING",
        "COMPLETED",
        "FAILED",
    }


def test_employment_type_matches_database_constraint():
    # Must stay in sync with the CHECK constraint in jobs.
    assert {e.value for e in EmploymentType} == {
        "full_time",
        "part_time",
        "contract",
        "internship",
        "temporary",
        "apprenticeship",
        "other",
    }
