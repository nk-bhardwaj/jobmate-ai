"""Per-user application tracking for saved jobs.

One row per ``(user_id, job_id)`` (enforced by a unique constraint), so saving
the same job twice can never create duplicate tracking records. Every query
filters by ``user_id``; a caller can only read or change their own rows.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class ApplicationStatus(StrEnum):
    SAVED = "SAVED"
    APPLIED = "APPLIED"
    INTERVIEW = "INTERVIEW"
    REJECTED = "REJECTED"
    OFFER = "OFFER"


class ApplicationJobSummary(BaseModel):
    id: str
    title: str
    company: str | None = None
    location: str | None = None
    employment_type: str
    application_url: str
    posted_at: datetime | None = None


class ApplicationCreate(BaseModel):
    """Create a tracking record. Defaults come from the job when omitted."""

    status: ApplicationStatus = ApplicationStatus.SAVED
    applied_at: date | None = None
    notes: str | None = Field(default=None, max_length=10_000)
    application_url: str | None = Field(default=None, min_length=1, max_length=2048)


class ApplicationUpdate(BaseModel):
    """Partial update; omitted fields keep their stored value."""

    status: ApplicationStatus | None = None
    applied_at: date | None = None
    notes: str | None = Field(default=None, max_length=10_000)
    application_url: str | None = Field(default=None, min_length=1, max_length=2048)

    @model_validator(mode="after")
    def _require_a_change(self) -> ApplicationUpdate:
        if not self.model_fields_set:
            raise ValueError("No fields to update")
        return self


class ApplicationResponse(BaseModel):
    id: str
    status: ApplicationStatus
    applied_at: date | None = None
    notes: str | None = None
    application_url: str
    created_at: datetime
    updated_at: datetime
    job: ApplicationJobSummary


class ApplicationListResponse(BaseModel):
    items: list[ApplicationResponse]
    total: int
    stats: dict[str, int] = Field(default_factory=dict)


class CoverLetterUpdate(BaseModel):
    """The user's edited draft."""

    content: str = Field(min_length=1, max_length=6_000)


class CoverLetterResponse(BaseModel):
    application_id: str
    content: str
    generated_at: datetime | None = None
    edited_at: datetime | None = None
    updated_at: datetime
