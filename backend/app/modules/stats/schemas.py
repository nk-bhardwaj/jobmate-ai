"""Per-user aggregate counters returned by the stats endpoint."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ResumeStats(BaseModel):
    total: int = 0
    analyzed: int = 0
    pending: int = 0
    processing: int = 0
    failed: int = 0


class DiscoveryStats(BaseModel):
    jobs_discovered: int = 0
    total_runs: int = 0
    completed_runs: int = 0
    failed_runs: int = 0
    active_runs: int = 0
    last_run_at: datetime | None = None


class MatchStats(BaseModel):
    total: int = 0
    relevant: int = 0
    high_relevance: int = 0
    average_score: int | None = None
    top_score: int | None = None
    last_matched_at: datetime | None = None


class ApplicationStats(BaseModel):
    total: int = 0
    saved: int = 0
    applied: int = 0
    interview: int = 0
    rejected: int = 0
    offer: int = 0


class UserStatsResponse(BaseModel):
    user_id: str
    member_since: datetime | None = None
    resumes: ResumeStats = Field(default_factory=ResumeStats)
    discovery: DiscoveryStats = Field(default_factory=DiscoveryStats)
    matches: MatchStats = Field(default_factory=MatchStats)
    applications: ApplicationStats = Field(default_factory=ApplicationStats)
