"""Read/write operations behind the authenticated job discovery APIs.

Kept in the jobs service layer so route handlers stay thin. Every user-specific
query filters by ``user_id``; shared jobs are only returned together with the
caller's own match.
"""

from __future__ import annotations

import json

from app.core.database import get_db_connection
from app.modules.jobs.schemas import DiscoveryStatus, EmploymentType
from app.modules.resumes.schemas import ParseStatus

_RUN_COLUMNS = (
    "id, resume_id, status, jobs_found, matches_created, error, "
    "created_at, started_at, completed_at"
)

_JOB_COLUMNS = (
    "j.id, j.provider, j.external_id, j.title, j.company, j.location, j.description, "
    "j.employment_type, j.salary_min, j.salary_max, j.currency, j.salary_period, "
    "j.application_url, j.posted_at"
)

_MATCH_COLUMNS = (
    "m.relevance_score, m.relevance_summary, m.matching_skills, m.missing_skills, "
    "m.experience_assessment, m.resume_id, m.updated_at"
)


class ResumeNotReadyError(Exception):
    """The resume exists but has not completed parsing."""


def _as_list(value) -> list[str]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return []
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def _run_dict(row) -> dict:
    return {
        "id": str(row[0]),
        "resume_id": str(row[1]) if row[1] is not None else None,
        "status": row[2],
        "jobs_found": int(row[3] or 0),
        "matches_created": int(row[4] or 0),
        "error": row[5][:500] if isinstance(row[5], str) else None,
        "created_at": row[6],
        "started_at": row[7],
        "completed_at": row[8],
    }


def _job_dict(row) -> dict:
    return {
        "id": str(row[0]),
        "provider": row[1],
        "external_id": row[2],
        "title": row[3],
        "company": row[4],
        "location": row[5],
        "description": row[6],
        "employment_type": row[7],
        "salary_min": row[8],
        "salary_max": row[9],
        "currency": row[10],
        "salary_period": row[11],
        "application_url": row[12],
        "posted_at": row[13],
    }


def _match_dict(row, job_id: str) -> dict:
    return {
        "job_id": str(job_id),
        "relevance_score": round(float(row[0]) * 100),
        "explanation": row[1],
        "matching_skills": _as_list(row[2]),
        "missing_skills": _as_list(row[3]),
        "experience_assessment": row[4],
        "resume_id": str(row[5]) if row[5] is not None else None,
        "matched_at": row[6],
    }


class JobService:
    """Business logic for discovery runs and job matches."""

    def request_discovery(self, user_id: str, resume_id: str) -> dict:
        """Return an active discovery run, creating one when none exists.

        Raises ``ValueError`` when the resume is missing or owned by another
        user, and ``ResumeNotReadyError`` when parsing has not completed.
        """

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT parse_status FROM resumes WHERE id = %s AND user_id = %s",
                (resume_id, user_id),
            )
            resume = cur.fetchone()
            if resume is None:
                raise ValueError("Resume not found or access denied")
            if resume[0] != ParseStatus.COMPLETED.value:
                raise ResumeNotReadyError("Resume parsing is not complete")

            cur.execute(
                f"""
                SELECT {_RUN_COLUMNS}
                FROM job_discovery_runs
                WHERE user_id = %s AND resume_id = %s
                  AND status IN (%s, %s)
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (
                    user_id,
                    resume_id,
                    DiscoveryStatus.PENDING.value,
                    DiscoveryStatus.PROCESSING.value,
                ),
            )
            active = cur.fetchone()
            if active is not None:
                return _run_dict(active)

            cur.execute(
                f"""
                INSERT INTO job_discovery_runs (user_id, resume_id, status)
                SELECT %s, %s, %s
                WHERE NOT EXISTS (
                    SELECT 1 FROM job_discovery_runs
                    WHERE resume_id = %s AND status IN (%s, %s)
                )
                RETURNING {_RUN_COLUMNS}
                """,
                (
                    user_id,
                    resume_id,
                    DiscoveryStatus.PENDING.value,
                    resume_id,
                    DiscoveryStatus.PENDING.value,
                    DiscoveryStatus.PROCESSING.value,
                ),
            )
            created = cur.fetchone()
            conn.commit()

        if created is not None:
            return _run_dict(created)
        # Lost a creation race: return the winner instead of failing.
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT {_RUN_COLUMNS}
                FROM job_discovery_runs
                WHERE user_id = %s AND resume_id = %s
                  AND status IN (%s, %s)
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (
                    user_id,
                    resume_id,
                    DiscoveryStatus.PENDING.value,
                    DiscoveryStatus.PROCESSING.value,
                ),
            )
            active = cur.fetchone()
        if active is None:
            raise ValueError("Could not create a discovery run")
        return _run_dict(active)

    def get_discovery_run(self, user_id: str, run_id: str) -> dict:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT {_RUN_COLUMNS} FROM job_discovery_runs WHERE id = %s AND user_id = %s",
                (run_id, user_id),
            )
            row = cur.fetchone()

        if row is None:
            raise ValueError("Discovery run not found")
        return _run_dict(row)

    def list_recommended(
        self,
        user_id: str,
        *,
        limit: int,
        offset: int,
        employment_type: EmploymentType | None = None,
        min_relevance: int | None = None,
    ) -> dict:
        where = ["m.user_id = %s"]
        params: list[object] = [user_id]
        if employment_type is not None:
            where.append("j.employment_type = %s")
            params.append(employment_type.value)
        if min_relevance is not None:
            where.append("m.relevance_score >= %s")
            params.append(min_relevance / 100.0)
        where_sql = " AND ".join(where)

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT COUNT(*)
                FROM job_matches m
                JOIN jobs j ON j.id = m.job_id
                WHERE {where_sql}
                """,
                tuple(params),
            )
            total = int(cur.fetchone()[0])

            cur.execute(
                f"""
                SELECT {_JOB_COLUMNS}, {_MATCH_COLUMNS}
                FROM job_matches m
                JOIN jobs j ON j.id = m.job_id
                WHERE {where_sql}
                ORDER BY m.relevance_score DESC, m.updated_at DESC
                LIMIT %s OFFSET %s
                """,
                (*params, limit, offset),
            )
            rows = cur.fetchall()

        items = []
        for row in rows:
            job = _job_dict(row)
            job["match"] = _match_dict(row[14:], job["id"])
            items.append(job)

        return {"items": items, "total": total, "limit": limit, "offset": offset}

    def get_job(self, user_id: str, job_id: str) -> dict:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT {_JOB_COLUMNS}, {_MATCH_COLUMNS}
                FROM jobs j
                LEFT JOIN job_matches m
                  ON m.job_id = j.id AND m.user_id = %s
                WHERE j.id = %s
                """,
                (user_id, job_id),
            )
            row = cur.fetchone()

        if row is None:
            raise ValueError("Job not found")

        job = _job_dict(row)
        job["match"] = _match_dict(row[14:], job["id"]) if row[14] is not None else None
        return job

    def get_match(self, user_id: str, job_id: str) -> dict:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT job_id, {_MATCH_COLUMNS}
                FROM job_matches
                WHERE user_id = %s AND job_id = %s
                """,
                (user_id, job_id),
            )
            row = cur.fetchone()

        if row is None:
            raise ValueError("Match not found")
        return _match_dict(row[1:], row[0])


job_service = JobService()
