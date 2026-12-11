"""Local calendar_events persistence plus Google sync, filtered by user.

Every query filters by ``user_id``; events always belong to one of the caller's
own applications. Google is only touched after an explicit create/update/delete
request; the local row is the source of truth for what Northline shows.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.core.database import get_db_connection
from app.modules.calendar.google_calendar import CalendarService, calendar_service
from app.modules.calendar.schemas import CalendarEventKind

_COLUMNS = (
    "e.id, e.application_id, e.kind, e.title, e.starts_at, e.duration_minutes, "
    "e.location, e.notes, e.google_event_id, e.created_at, e.updated_at"
)


class CalendarEventNotFoundError(ValueError):
    """The event does not exist or belongs to another user."""


class ApplicationNotOwnedError(ValueError):
    """The application does not exist or belongs to another user."""


def _event_dict(row) -> dict:
    return {
        "id": str(row[0]),
        "application_id": str(row[1]),
        "kind": row[2],
        "title": row[3],
        "starts_at": row[4],
        "duration_minutes": int(row[5]),
        "location": row[6],
        "notes": row[7],
        "synced_to_google": row[8] is not None,
        "created_at": row[9],
        "updated_at": row[10],
    }


def default_title(kind: CalendarEventKind, job_title: str, company: str | None) -> str:
    at = f" at {company}" if company else ""
    if kind is CalendarEventKind.INTERVIEW:
        return f"Interview — {job_title}{at}"
    return f"Follow up — {job_title}{at}"


def _google_payload(row, *, title, starts_at, duration_minutes, location, notes) -> dict:
    return {
        "title": title,
        "starts_at": starts_at,
        "duration_minutes": duration_minutes,
        "location": location,
        "notes": notes,
    }


class CalendarEventService:
    def __init__(self, service: CalendarService | None = None) -> None:
        self._google = service or calendar_service

    def _load(self, user_id: str, event_id: str):
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM calendar_events e WHERE e.id = %s AND e.user_id = %s",
                (event_id, user_id),
            )
            row = cur.fetchone()
        if row is None:
            raise CalendarEventNotFoundError("Event not found")
        return row

    def list_upcoming(self, user_id: str, *, days: int = 30) -> dict:
        horizon = datetime.now(UTC) + timedelta(days=days)
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT {_COLUMNS}
                FROM calendar_events e
                WHERE e.user_id = %s AND e.starts_at >= now() - interval '12 hours'
                  AND e.starts_at <= %s
                ORDER BY e.starts_at ASC
                """,
                (user_id, horizon),
            )
            items = [_event_dict(row) for row in cur.fetchall()]
        return {"items": items}

    def list_for_application(self, user_id: str, application_id: str) -> dict:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT 1 FROM applications WHERE id = %s AND user_id = %s
                """,
                (application_id, user_id),
            )
            if cur.fetchone() is None:
                raise ApplicationNotOwnedError("Application not found")
            cur.execute(
                f"""
                SELECT {_COLUMNS}
                FROM calendar_events e
                WHERE e.user_id = %s AND e.application_id = %s
                ORDER BY e.starts_at ASC
                """,
                (user_id, application_id),
            )
            items = [_event_dict(row) for row in cur.fetchall()]
        return {"items": items}

    def create(self, user_id: str, application_id: str, payload) -> dict:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT title, company FROM jobs j JOIN applications a ON a.job_id = j.id "
                "WHERE a.id = %s AND a.user_id = %s",
                (application_id, user_id),
            )
            application = cur.fetchone()
        if application is None:
            raise ApplicationNotOwnedError("Application not found")

        fields = {
            "title": payload.title or default_title(payload.kind, application[0], application[1]),
            "starts_at": payload.starts_at,
            "duration_minutes": payload.duration_minutes,
            "location": payload.location,
            "notes": payload.notes,
        }
        # Google first: a failure leaves nothing stored locally.
        google_event_id = self._google.create_event(user_id, fields)

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                INSERT INTO calendar_events (
                    user_id, application_id, kind, title, starts_at, duration_minutes,
                    location, notes, google_event_id
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING {_COLUMNS.replace("e.", "")}
                """,
                (
                    user_id,
                    application_id,
                    payload.kind.value,
                    fields["title"],
                    fields["starts_at"],
                    fields["duration_minutes"],
                    fields["location"],
                    fields["notes"],
                    google_event_id,
                ),
            )
            row = cur.fetchone()
            conn.commit()
        return _event_dict(row)

    def update(self, user_id: str, event_id: str, payload) -> dict:
        row = self._load(user_id, event_id)
        current = _event_dict(row)
        changes = payload.model_dump(exclude_unset=True)
        merged = {**current, **changes}
        if row[8] is not None:
            self._google.update_event(
                user_id,
                row[8],
                _google_payload(
                    row,
                    title=merged["title"],
                    starts_at=merged["starts_at"],
                    duration_minutes=merged["duration_minutes"],
                    location=merged["location"],
                    notes=merged["notes"],
                ),
            )

        assignments = []
        params: list[object] = []
        for field, value in changes.items():
            assignments.append(f"{field} = %s")
            params.append(value.value if isinstance(value, CalendarEventKind) else value)
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                UPDATE calendar_events SET {", ".join(assignments)}, updated_at = now()
                WHERE id = %s AND user_id = %s
                """,
                (*params, event_id, user_id),
            )
            conn.commit()
        return _event_dict(self._load(user_id, event_id))

    def delete(self, user_id: str, event_id: str) -> None:
        row = self._load(user_id, event_id)
        if row[8] is not None:
            self._google.delete_event(user_id, row[8])
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "DELETE FROM calendar_events WHERE id = %s AND user_id = %s",
                (event_id, user_id),
            )
            conn.commit()


calendar_event_service = CalendarEventService()
