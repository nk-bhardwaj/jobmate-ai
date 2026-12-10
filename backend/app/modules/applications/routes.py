"""Authenticated application tracking endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.modules.applications.schemas import (
    ApplicationCreate,
    ApplicationListResponse,
    ApplicationResponse,
    ApplicationStatus,
    ApplicationUpdate,
)
from app.modules.applications.service import (
    ApplicationNotFoundError,
    ApplicationService,
    DuplicateApplicationError,
    JobNotFoundError,
    application_service,
)

router = APIRouter(tags=["Applications"])

_application_service = application_service


def _get_service() -> ApplicationService:
    return _application_service


def _get_require_auth():
    from app.core.middleware import require_auth

    return require_auth


@router.get("", response_model=ApplicationListResponse)
async def list_applications(
    status: ApplicationStatus | None = Query(default=None),
    user_id: str = Depends(_get_require_auth()),
    service: ApplicationService = Depends(_get_service),
):
    """List the caller's tracked jobs with per-status counts."""
    return ApplicationListResponse(**service.list_applications(user_id, status=status))


@router.post(
    "/jobs/{job_id}",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def save_job(
    job_id: UUID,
    payload: ApplicationCreate | None = None,
    user_id: str = Depends(_get_require_auth()),
    service: ApplicationService = Depends(_get_service),
):
    """Start tracking a job. A second save of the same job returns 409."""
    try:
        data = service.create_application(user_id, str(job_id), payload or ApplicationCreate())
    except JobNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DuplicateApplicationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return ApplicationResponse(**data)


@router.get("/jobs/{job_id}", response_model=ApplicationResponse)
async def get_job_application(
    job_id: UUID,
    user_id: str = Depends(_get_require_auth()),
    service: ApplicationService = Depends(_get_service),
):
    """Return the caller's record for one job, if any."""
    try:
        data = service.get_application(user_id, str(job_id))
    except ApplicationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApplicationResponse(**data)


@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(
    application_id: UUID,
    user_id: str = Depends(_get_require_auth()),
    service: ApplicationService = Depends(_get_service),
):
    """Return one of the caller's application records."""
    try:
        data = service.get_application(user_id, str(application_id))
    except ApplicationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApplicationResponse(**data)


@router.patch("/{application_id}", response_model=ApplicationResponse)
async def update_application(
    application_id: UUID,
    payload: ApplicationUpdate,
    user_id: str = Depends(_get_require_auth()),
    service: ApplicationService = Depends(_get_service),
):
    """Update status, applied date, notes, or application URL."""
    try:
        data = service.update_application(user_id, str(application_id), payload)
    except ApplicationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApplicationResponse(**data)


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_application(
    application_id: UUID,
    user_id: str = Depends(_get_require_auth()),
    service: ApplicationService = Depends(_get_service),
):
    """Stop tracking an application."""
    try:
        service.delete_application(user_id, str(application_id))
    except ApplicationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
