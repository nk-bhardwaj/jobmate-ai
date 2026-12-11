"""Read/write operations for application tracking. Kept thin like the jobs service."""

from __future__ import annotations

from app.core.database import get_db_connection
from app.modules.applications.cover_letter import generate_cover_letter
from app.modules.applications.schemas import ApplicationStatus

_COLUMNS = (
    "a.id, a.status, a.applied_at, a.notes, a.application_url, "
    "a.created_at, a.updated_at, "
    "j.id, j.title, j.company, j.location, j.employment_type, "
    "j.application_url, j.posted_at"
)


class ApplicationNotFoundError(ValueError):
    """The application does not exist or belongs to another user."""


class JobNotFoundError(ValueError):
    """The job does not exist."""


class DuplicateApplicationError(ValueError):
    """The user is already tracking this job."""


def _application_dict(row) -> dict:
    return {
        "id": str(row[0]),
        "status": row[1],
        "applied_at": row[2],
        "notes": row[3],
        "application_url": row[4],
        "created_at": row[5],
        "updated_at": row[6],
        "job": {
            "id": str(row[7]),
            "title": row[8],
            "company": row[9],
            "location": row[10],
            "employment_type": row[11],
            "application_url": row[12],
            "posted_at": row[13],
        },
    }


class ApplicationService:
    def list_applications(self, user_id: str, *, status: ApplicationStatus | None = None) -> dict:
        where = ["a.user_id = %s"]
        params: list[object] = [user_id]
        if status is not None:
            where.append("a.status = %s")
            params.append(status.value)

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT {_COLUMNS}
                FROM applications a
                JOIN jobs j ON j.id = a.job_id
                WHERE {" AND ".join(where)}
                ORDER BY a.updated_at DESC
                """,
                tuple(params),
            )
            items = [_application_dict(row) for row in cur.fetchall()]

            cur.execute(
                """
                SELECT status, COUNT(*) FROM applications WHERE user_id = %s GROUP BY status
                """,
                (user_id,),
            )
            counts = dict(cur.fetchall())

        stats = {member.value: int(counts.get(member.value, 0)) for member in ApplicationStatus}
        stats["total"] = sum(stats.values())
        return {"items": items, "total": len(items), "stats": stats}

    def get_application(self, user_id: str, application_id: str) -> dict:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT {_COLUMNS}
                FROM applications a
                JOIN jobs j ON j.id = a.job_id
                WHERE a.id = %s AND a.user_id = %s
                """,
                (application_id, user_id),
            )
            row = cur.fetchone()

        if row is None:
            raise ApplicationNotFoundError("Application not found")
        return _application_dict(row)

    def create_application(self, user_id: str, job_id: str, payload) -> dict:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT application_url FROM jobs WHERE id = %s", (job_id,))
            job = cur.fetchone()
            if job is None:
                raise JobNotFoundError("Job not found")

            cur.execute(
                """
                INSERT INTO applications (user_id, job_id, status, applied_at, notes, application_url)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (user_id, job_id) DO NOTHING
                RETURNING id
                """,
                (
                    user_id,
                    job_id,
                    payload.status.value,
                    payload.applied_at,
                    payload.notes,
                    payload.application_url or job[0],
                ),
            )
            created = cur.fetchone()
            conn.commit()

        if created is None:
            raise DuplicateApplicationError("This job is already tracked")
        return self.get_application(user_id, str(created[0]))

    def update_application(self, user_id: str, application_id: str, payload) -> dict:
        changes = payload.model_dump(exclude_unset=True)
        assignments = []
        params: list[object] = []
        for field, value in changes.items():
            assignments.append(f"{field} = %s")
            params.append(value.value if isinstance(value, ApplicationStatus) else value)

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                UPDATE applications
                SET {", ".join(assignments)}, updated_at = now()
                WHERE id = %s AND user_id = %s
                RETURNING id
                """,
                (*params, application_id, user_id),
            )
            updated = cur.fetchone()
            conn.commit()

        if updated is None:
            raise ApplicationNotFoundError("Application not found")
        return self.get_application(user_id, application_id)

    def delete_application(self, user_id: str, application_id: str) -> None:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "DELETE FROM applications WHERE id = %s AND user_id = %s",
                (application_id, user_id),
            )
            deleted = cur.rowcount
            conn.commit()

        if not deleted:
            raise ApplicationNotFoundError("Application not found")

    # --- cover letters ---------------------------------------------------

    def _owned_application_job(self, user_id: str, application_id: str, cur) -> tuple | None:
        cur.execute(
            """
            SELECT j.title, j.company, j.location, j.employment_type, j.description
            FROM applications a
            JOIN jobs j ON j.id = a.job_id
            WHERE a.id = %s AND a.user_id = %s
            """,
            (application_id, user_id),
        )
        return cur.fetchone()

    def _cover_letter_dict(self, application_id: str, row) -> dict:
        return {
            "application_id": str(application_id),
            "content": row[0],
            "generated_at": row[1],
            "edited_at": row[2],
            "updated_at": row[3],
        }

    def get_cover_letter(self, user_id: str, application_id: str) -> dict | None:
        with get_db_connection() as conn, conn.cursor() as cur:
            if self._owned_application_job(user_id, application_id, cur) is None:
                raise ApplicationNotFoundError("Application not found")
            cur.execute(
                """
                SELECT content, generated_at, edited_at, updated_at
                FROM cover_letters WHERE application_id = %s
                """,
                (application_id,),
            )
            row = cur.fetchone()

        return None if row is None else self._cover_letter_dict(application_id, row)

    def save_cover_letter(self, user_id: str, application_id: str, content: str) -> dict:
        """Upsert the user's edited draft, keeping the original generated time."""
        with get_db_connection() as conn, conn.cursor() as cur:
            if self._owned_application_job(user_id, application_id, cur) is None:
                raise ApplicationNotFoundError("Application not found")
            cur.execute(
                """
                INSERT INTO cover_letters (application_id, content, edited_at)
                VALUES (%s, %s, now())
                ON CONFLICT (application_id) DO UPDATE
                SET content = EXCLUDED.content, edited_at = now(), updated_at = now()
                """,
                (application_id, content),
            )
            conn.commit()

        saved = self.get_cover_letter(user_id, application_id)
        assert saved is not None  # just upserted
        return saved

    def generate_cover_letter(self, user_id: str, application_id: str) -> dict:
        """Generate and store a fresh cover letter, overwriting any draft."""
        with get_db_connection() as conn, conn.cursor() as cur:
            job_row = self._owned_application_job(user_id, application_id, cur)
            cur.execute(
                """
                SELECT parsed_data
                FROM resumes
                WHERE user_id = %s AND parse_status = 'COMPLETED' AND parsed_data IS NOT NULL
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (user_id,),
            )
            resume_row = cur.fetchone()

        if job_row is None:
            raise ApplicationNotFoundError("Application not found")
        if resume_row is None:
            raise ValueError("Upload and parse a resume before generating a cover letter")

        job = {
            "title": job_row[0],
            "company": job_row[1],
            "location": job_row[2],
            "employment_type": job_row[3],
            "description": job_row[4],
        }
        content = generate_cover_letter(resume_data=resume_row[0], job=job)

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO cover_letters (application_id, content, generated_at)
                VALUES (%s, %s, now())
                ON CONFLICT (application_id) DO UPDATE
                SET content = EXCLUDED.content,
                    generated_at = now(),
                    edited_at = NULL,
                    updated_at = now()
                """,
                (application_id, content),
            )
            conn.commit()

        generated = self.get_cover_letter(user_id, application_id)
        assert generated is not None
        return generated


application_service = ApplicationService()
