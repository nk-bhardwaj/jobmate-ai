"""Common (normalized) structures for job discovery.

Provider adapters must map every provider response into
:class:`NormalizedJob` before upserting into the shared ``jobs`` table. The
original provider payload is preserved unchanged in ``raw`` for debugging and
future improvements.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DiscoveryStatus(StrEnum):
    """Lifecycle states for a job discovery run.

    Mirrors the resume parsing lifecycle so runs can use the same atomic
    claim/recovery pattern (status in PostgreSQL is the source of truth).
    """

    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class EmploymentType(StrEnum):
    """Normalized employment type accepted by the database CHECK constraint."""

    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    INTERNSHIP = "internship"
    TEMPORARY = "temporary"
    APPRENTICESHIP = "apprenticeship"
    OTHER = "other"


class SalaryPeriod(StrEnum):
    """Normalized salary period accepted by the database CHECK constraint."""

    YEAR = "year"
    MONTH = "month"
    WEEK = "week"
    DAY = "day"
    HOUR = "hour"


class NormalizedJob(BaseModel):
    """A job listing normalized from any provider.

    ``provider`` + ``external_id`` form the deduplication key (one shared row
    per provider listing). ``application_url`` is the user-facing apply link;
    ``external_id`` is the provider's stable job ID or canonical job URL.
    """

    model_config = ConfigDict(extra="ignore")

    provider: str = Field(min_length=1, max_length=64)
    external_id: str = Field(min_length=1, max_length=1024)
    title: str = Field(min_length=1, max_length=500)
    company: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=20_000)
    employment_type: EmploymentType = EmploymentType.OTHER
    salary_min: float | None = Field(default=None, ge=0)
    salary_max: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=8)
    salary_period: SalaryPeriod | None = None
    application_url: str = Field(min_length=1, max_length=2048)
    posted_at: datetime | None = None
    raw: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_salary(self) -> NormalizedJob:
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_min > self.salary_max
        ):
            raise ValueError("salary_min must not exceed salary_max")
        if self.salary_period is None and (
            self.salary_min is not None or self.salary_max is not None
        ):
            raise ValueError("salary_period is required when a salary value is present")
        return self


class DiscoveryRequest(BaseModel):
    """Start a discovery run for one of the caller's parsed resumes."""

    resume_id: UUID


class DiscoveryRunResponse(BaseModel):
    id: str
    resume_id: str | None = None
    status: DiscoveryStatus
    jobs_found: int = 0
    matches_created: int = 0
    error: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


class JobMatchResponse(BaseModel):
    """User-specific AI evaluation of one job."""

    job_id: str
    relevance_score: int = Field(ge=0, le=100)
    explanation: str | None = None
    matching_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    experience_assessment: str | None = None
    resume_id: str | None = None
    matched_at: datetime | None = None


class JobResponse(BaseModel):
    id: str
    provider: str
    external_id: str
    title: str
    company: str | None = None
    location: str | None = None
    description: str | None = None
    employment_type: EmploymentType
    salary_min: float | None = None
    salary_max: float | None = None
    currency: str | None = None
    salary_period: SalaryPeriod | None = None
    application_url: str
    posted_at: datetime | None = None


class JobDetailResponse(JobResponse):
    match: JobMatchResponse | None = None


class RecommendedJobResponse(JobResponse):
    match: JobMatchResponse


class RecommendedJobsResponse(BaseModel):
    items: list[RecommendedJobResponse]
    total: int
    limit: int
    offset: int
