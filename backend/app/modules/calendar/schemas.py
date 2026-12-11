"""Calendar schemas: connection state and interview/reminder events."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class CalendarConnectionStatus(BaseModel):
    """Connection state only. Tokens are never returned."""

    connected: bool
    scope: str | None = None
    connected_at: datetime | None = None
    revoked_at: datetime | None = None


class CalendarConnectResponse(BaseModel):
    authorization_url: str


class CalendarEventKind(StrEnum):
    INTERVIEW = "INTERVIEW"
    REMINDER = "REMINDER"


class CalendarEventCreate(BaseModel):
    """Only created from an explicit user action on an owned application."""

    kind: CalendarEventKind
    # Local wall-clock time from the browser; the client sends the user's offset.
    starts_at: datetime
    duration_minutes: int = Field(default=60, ge=5, le=1440)
    title: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=300)
    notes: str | None = Field(default=None, max_length=5000)


class CalendarEventUpdate(BaseModel):
    starts_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=5, le=1440)
    title: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=300)
    notes: str | None = Field(default=None, max_length=5000)


class CalendarEventResponse(BaseModel):
    id: str
    application_id: str
    kind: CalendarEventKind
    title: str
    starts_at: datetime
    duration_minutes: int
    location: str | None = None
    notes: str | None = None
    synced_to_google: bool
    created_at: datetime
    updated_at: datetime


class UpcomingCalendarEvents(BaseModel):
    items: list[CalendarEventResponse]
