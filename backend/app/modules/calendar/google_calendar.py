"""Read/write Google Calendar events for a connected user.

Only the events Northline created (tracked by ``google_event_id``) are ever
touched. Local rows in ``calendar_events`` are the source of truth: a Calendar
API failure surfaces as an error and the local row is rolled back.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx

from app.modules.calendar.service import (
    CalendarApiError,
    CalendarOAuthService,
    calendar_oauth_service,
)

CALENDAR_API_BASE = "https://www.googleapis.com/calendar/v3/calendars/primary/events"


class _CalendarClient:
    def __init__(self, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(timeout=30.0)

    def _request(self, method: str, url: str, access_token: str, **kwargs) -> dict | None:
        try:
            response = self._client.request(
                method, url, headers={"Authorization": f"Bearer {access_token}"}, **kwargs
            )
        except httpx.HTTPError as exc:
            raise CalendarApiError("Could not reach Google Calendar") from exc
        if response.status_code == 404 and method == "DELETE":
            return None  # already gone at Google; treat delete as idempotent
        if response.status_code in (401, 403):
            raise CalendarApiError("Google Calendar rejected the request")
        if response.status_code not in (200, 201, 204):
            raise CalendarApiError(f"Google Calendar returned HTTP {response.status_code}")
        if method == "DELETE":
            return None
        try:
            payload = response.json()
        except ValueError as exc:
            raise CalendarApiError("Google Calendar returned an unprocessable response") from exc
        if not isinstance(payload, dict):
            raise CalendarApiError("Google Calendar returned an unprocessable response")
        return payload

    def create(self, access_token: str, body: dict) -> str:
        payload = self._request("POST", CALENDAR_API_BASE, access_token, json=body) or {}
        event_id = payload.get("id")
        if not isinstance(event_id, str):
            raise CalendarApiError("Google Calendar returned no event id")
        return event_id

    def update(self, access_token: str, event_id: str, body: dict) -> None:
        self._request("PATCH", f"{CALENDAR_API_BASE}/{event_id}", access_token, json=body)

    def delete(self, access_token: str, event_id: str) -> None:
        self._request("DELETE", f"{CALENDAR_API_BASE}/{event_id}", access_token)


def event_body(
    *,
    title: str,
    starts_at: datetime,
    duration_minutes: int,
    location: str | None,
    notes: str | None,
) -> dict:
    end = starts_at + timedelta(minutes=duration_minutes)
    body: dict = {
        "summary": title,
        "start": {"dateTime": starts_at.astimezone(UTC).isoformat()},
        "end": {"dateTime": end.astimezone(UTC).isoformat()},
    }
    if location:
        body["location"] = location
    if notes:
        body["description"] = notes
    return body


class CalendarService:
    """Pushes local ``calendar_events`` rows to Google Calendar."""

    def __init__(
        self, *, oauth: CalendarOAuthService | None = None, client: _CalendarClient | None = None
    ) -> None:
        self._oauth = oauth or calendar_oauth_service
        self._client = client or _CalendarClient()

    def create_event(self, user_id: str, event: dict) -> str:
        access_token = self._oauth.get_access_token(user_id)
        return self._client.create(access_token, event_body(**event))

    def update_event(self, user_id: str, google_event_id: str, event: dict) -> None:
        access_token = self._oauth.get_access_token(user_id)
        self._client.update(access_token, google_event_id, event_body(**event))

    def delete_event(self, user_id: str, google_event_id: str) -> None:
        access_token = self._oauth.get_access_token(user_id)
        self._client.delete(access_token, google_event_id)


calendar_service = CalendarService()
