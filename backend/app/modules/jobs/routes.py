"""Authenticated job discovery and matching endpoints."""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.modules.jobs.schemas import (
    DiscoveryRequest,
    DiscoveryRunResponse,
    EmploymentType,
    JobDetailResponse,
    JobMatchResponse,
    RecommendedJobsResponse,
)
from app.modules.jobs.service import JobService, ResumeNotReadyError, job_service
from app.workers.tasks.discovery import enqueue_job_discovery

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Jobs"])

_job_service = job_service


def _get_service() -> JobService:
    return _job_service


def _get_require_auth():
    from app.core.middleware import require_auth

    return require_auth


@router.post(
    "/discover",
    response_model=DiscoveryRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_discovery(
    payload: DiscoveryRequest,
    user_id: str = Depends(_get_require_auth()),
    service: JobService = Depends(_get_service),
):
    """Start a discovery run for an owned, successfully parsed resume.

    An existing PENDING/PROCESSING run for the same resume is returned instead
    of creating a duplicate.
    """

    try:
        data = service.request_discovery(user_id, str(payload.resume_id))
    except ResumeNotReadyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    # The run row is the source of truth; failed enqueues are retried by the
    # recovery sweep, so the request still succeeds.
    enqueue_job_discovery(data["id"])
    return DiscoveryRunResponse(**data)


@router.get("/discovery/{run_id}", response_model=DiscoveryRunResponse)
async def get_discovery_run(
    run_id: UUID,
    user_id: str = Depends(_get_require_auth()),
    service: JobService = Depends(_get_service),
):
    """Return status and results for an owned discovery run."""

    try:
        data = service.get_discovery_run(user_id, str(run_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return DiscoveryRunResponse(**data)


@router.get("/recommended", response_model=RecommendedJobsResponse)
async def list_recommended_jobs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    employment_type: EmploymentType | None = Query(default=None),
    min_relevance: int | None = Query(default=None, ge=0, le=100),
    user_id: str = Depends(_get_require_auth()),
    service: JobService = Depends(_get_service),
):
    """List the caller's matched jobs, best relevance first."""

    data = service.list_recommended(
        user_id,
        limit=limit,
        offset=offset,
        employment_type=employment_type,
        min_relevance=min_relevance,
    )
    return RecommendedJobsResponse(**data)


@router.get("/matches/{job_id}", response_model=JobMatchResponse)
async def get_job_match(
    job_id: UUID,
    user_id: str = Depends(_get_require_auth()),
    service: JobService = Depends(_get_service),
):
    """Return the caller's own match for a job; never another user's."""

    try:
        data = service.get_match(user_id, str(job_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return JobMatchResponse(**data)


@router.get("/{job_id}", response_model=JobDetailResponse)
async def get_job(
    job_id: UUID,
    user_id: str = Depends(_get_require_auth()),
    service: JobService = Depends(_get_service),
):
    """Return job details plus the caller's match when one exists."""

    try:
        data = service.get_job(user_id, str(job_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return JobDetailResponse(**data)
