"""Authenticated Google Calendar connection and event endpoints.

Calendar events are only created, changed, or deleted through these explicit
user-triggered calls; nothing runs automatically.
"""

from __future__ import annotations

import os
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse

from app.core.crypto import TokenEncryptionError
from app.core.google_oauth import GoogleProviderError
from app.modules.calendar.events import (
    ApplicationNotOwnedError,
    CalendarEventNotFoundError,
    CalendarEventService,
    calendar_event_service,
)
from app.modules.calendar.schemas import (
    CalendarConnectionStatus,
    CalendarConnectResponse,
    CalendarEventCreate,
    CalendarEventResponse,
    CalendarEventUpdate,
    UpcomingCalendarEvents,
)
from app.modules.calendar.service import (
    CalendarAuthorizationRevokedError,
    CalendarNotConfiguredError,
    CalendarNotConnectedError,
    CalendarOAuthError,
    CalendarOAuthService,
    calendar_oauth_service,
)

router = APIRouter(tags=["Calendar"])

_oauth_service = calendar_oauth_service
_event_service = calendar_event_service


def _get_service() -> CalendarOAuthService:
    return _oauth_service


def _get_event_service() -> CalendarEventService:
    return _event_service


def _get_require_auth():
    from app.core.middleware import require_auth

    return require_auth


@router.get("/connect", response_model=CalendarConnectResponse)
async def connect_calendar(
    user_id: str = Depends(_get_require_auth()),
    service: CalendarOAuthService = Depends(_get_service),
):
    """Return the Google consent URL for Google Calendar."""
    try:
        url = service.build_authorization_url(user_id)
    except CalendarNotConfiguredError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    return CalendarConnectResponse(authorization_url=url)


@router.get("/callback")
async def calendar_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    service: CalendarOAuthService = Depends(_get_service),
):
    """Google redirect target. Identity comes from the signed state value."""
    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")
    if error:
        return RedirectResponse(url=f"{frontend_url}/settings?calendar=error", status_code=303)

    try:
        service.complete_connection(state=state, code=code)
    except CalendarNotConfiguredError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except TokenEncryptionError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except GoogleProviderError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e)) from e
    except CalendarOAuthError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

    return RedirectResponse(url=f"{frontend_url}/settings?calendar=connected", status_code=303)


@router.get("/status", response_model=CalendarConnectionStatus)
async def calendar_status(
    user_id: str = Depends(_get_require_auth()),
    service: CalendarOAuthService = Depends(_get_service),
):
    return CalendarConnectionStatus(**service.get_status(user_id))


@router.delete("/connection", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_calendar(
    user_id: str = Depends(_get_require_auth()),
    service: CalendarOAuthService = Depends(_get_service),
):
    try:
        service.disconnect(user_id)
    except GoogleProviderError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e)) from e


@router.get("/events/upcoming", response_model=UpcomingCalendarEvents)
async def upcoming_events(
    user_id: str = Depends(_get_require_auth()),
    service: CalendarEventService = Depends(_get_event_service),
):
    """Interviews and reminders in the next 30 days for the dashboard."""
    return UpcomingCalendarEvents(**service.list_upcoming(user_id))


@router.get("/events/application/{application_id}", response_model=UpcomingCalendarEvents)
async def application_events(
    application_id: UUID,
    user_id: str = Depends(_get_require_auth()),
    service: CalendarEventService = Depends(_get_event_service),
):
    try:
        data = service.list_for_application(user_id, str(application_id))
    except ApplicationNotOwnedError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return UpcomingCalendarEvents(**data)


@router.post(
    "/events/application/{application_id}",
    response_model=CalendarEventResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_event(
    application_id: UUID,
    payload: CalendarEventCreate,
    user_id: str = Depends(_get_require_auth()),
    service: CalendarEventService = Depends(_get_event_service),
):
    """Create one interview or reminder — requires a connected calendar."""
    try:
        data = service.create(user_id, str(application_id), payload)
    except ApplicationNotOwnedError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (CalendarNotConnectedError, CalendarAuthorizationRevokedError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except GoogleProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return CalendarEventResponse(**data)


@router.patch("/events/{event_id}", response_model=CalendarEventResponse)
async def update_event(
    event_id: UUID,
    payload: CalendarEventUpdate,
    user_id: str = Depends(_get_require_auth()),
    service: CalendarEventService = Depends(_get_event_service),
):
    try:
        data = service.update(user_id, str(event_id), payload)
    except CalendarEventNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except GoogleProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return CalendarEventResponse(**data)


@router.delete("/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event(
    event_id: UUID,
    user_id: str = Depends(_get_require_auth()),
    service: CalendarEventService = Depends(_get_event_service),
):
    try:
        service.delete(user_id, str(event_id))
    except CalendarEventNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except GoogleProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
