"""AI-powered matching between stored jobs and a user's parsed resume.

One discovery run completes, then a bounded batch of recently seen jobs is
evaluated against the run's resume. Every AI result is validated with Pydantic
before it is written to ``job_matches``. Writes are idempotent through the
existing ``(user_id, job_id)`` unique constraint, and jobs already matched to
the same resume version are not evaluated again.

The current schema does not link jobs to the discovery run that found them
(``jobs`` has no run id and no join table). Jobs stored during the run are
approximated with ``jobs.last_seen_at >= run.created_at``; see the project
notes for the trade-off.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.ai import ai_client
from app.core.config import settings
from app.core.database import get_db_connection

logger = logging.getLogger(__name__)

_MAX_LIST_ITEMS = 20
_MAX_TEXT_LENGTH = 1000

MATCHING_SYSTEM_PROMPT = """\
You evaluate how well a job listing matches a candidate's resume.

Rules:
- Use only evidence present in the resume. Missing information is NOT experience.
- Never invent skills, qualifications, degrees, seniority, or experience.
- matching_skills: only skills explicitly evidenced in the resume and relevant to the job.
- missing_skills: job requirements the resume does not evidence. Do not treat them as confirmed.
- relevance_score: an integer from 0 to 100 for overall fit, based on skills first,
  then experience/seniority and job responsibilities.
- experience_assessment: concisely assess whether the evidenced experience and
  seniority fit the job.
- explanation: a short, evidence-based explanation referencing specifics from both sides.
"""

_RESUME_EVIDENCE_FIELDS = (
    "summary",
    "skills",
    "experience",
    "education",
    "certifications",
    "languages",
    "projects",
)


class JobMatchEvaluation(BaseModel):
    """Validated structured output of one job/resume evaluation."""

    model_config = ConfigDict(extra="ignore")

    relevance_score: int = Field(ge=0, le=100)
    matching_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    experience_assessment: str = ""
    explanation: str = ""

    @field_validator("matching_skills", "missing_skills", mode="before")
    @classmethod
    def _clean_skills(cls, values: Any) -> list[str]:
        if not isinstance(values, list):
            return []
        result: list[str] = []
        seen: set[str] = set()
        for value in values:
            if not isinstance(value, str):
                continue
            text = " ".join(value.split()).strip()
            if not text or text.casefold() in seen:
                continue
            seen.add(text.casefold())
            result.append(text[:200])
            if len(result) >= _MAX_LIST_ITEMS:
                break
        return result

    @field_validator("experience_assessment", "explanation", mode="before")
    @classmethod
    def _clean_text(cls, value: Any) -> str:
        if not isinstance(value, str):
            return ""
        return " ".join(value.split()).strip()[:_MAX_TEXT_LENGTH]


def _resume_evidence(parsed_data: dict) -> dict:
    return {key: parsed_data[key] for key in _RESUME_EVIDENCE_FIELDS if parsed_data.get(key)}


def evaluate_job_match(parsed_data: dict, job: dict) -> JobMatchEvaluation:
    """Evaluate one job against parsed resume data using the shared AI client."""

    evidence = _resume_evidence(parsed_data)
    if not evidence:
        raise ValueError("Resume has no evidence to evaluate job matches")

    prompt = (
        "Evaluate the job listing below for this candidate.\n\n"
        f"Resume evidence (JSON):\n{json.dumps(evidence, ensure_ascii=False, default=str, indent=2)}\n\n"
        f"Job listing (JSON):\n{json.dumps(job, ensure_ascii=False, default=str, indent=2)}\n\n"
        "Return the relevance score, matching skills, missing skills, experience "
        "assessment, and a concise explanation."
    )

    return ai_client.generate_structured(
        prompt,
        JobMatchEvaluation,
        system=MATCHING_SYSTEM_PROMPT,
        temperature=0.0,
    )


def _job_from_row(row: tuple) -> dict:
    return {
        "id": str(row[0]),
        "title": row[1],
        "company": row[2],
        "location": row[3],
        "description": row[4],
        "employment_type": row[5],
        "salary_min": row[6],
        "salary_max": row[7],
        "currency": row[8],
        "salary_period": row[9],
    }


def _save_match(
    *,
    user_id: str,
    job_id: str,
    resume_id: str,
    evaluation: JobMatchEvaluation,
) -> None:
    summary = evaluation.explanation or evaluation.experience_assessment or None

    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO job_matches (
                user_id, job_id, resume_id, relevance_score, relevance_summary,
                matching_skills, missing_skills, experience_assessment
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (user_id, job_id) DO UPDATE SET
                resume_id = EXCLUDED.resume_id,
                relevance_score = EXCLUDED.relevance_score,
                relevance_summary = EXCLUDED.relevance_summary,
                matching_skills = EXCLUDED.matching_skills,
                missing_skills = EXCLUDED.missing_skills,
                experience_assessment = EXCLUDED.experience_assessment
            """,
            (
                user_id,
                job_id,
                resume_id,
                evaluation.relevance_score / 100.0,
                summary,
                Jsonb(evaluation.matching_skills),
                Jsonb(evaluation.missing_skills),
                evaluation.experience_assessment or None,
            ),
        )
        conn.commit()


def _parse_parsed_data(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return None
    return value


def _evaluate_recent_jobs(
    *,
    user_id: str,
    resume_id: str,
    parsed_data: dict,
    parsed_at,
    since,
) -> int:
    """Evaluate and store matches for jobs seen since ``since``.

    Shared by discovery runs and Gmail syncs so both use the same AI pipeline
    and idempotent write. Individual failures are logged and skipped.
    """

    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT j.id, j.title, j.company, j.location, j.description,
                   j.employment_type, j.salary_min, j.salary_max, j.currency, j.salary_period
            FROM jobs j
            WHERE j.last_seen_at >= %s
              AND NOT EXISTS (
                  SELECT 1 FROM job_matches m
                  WHERE m.user_id = %s
                    AND m.job_id = j.id
                    AND m.resume_id IS NOT DISTINCT FROM %s
                    AND m.updated_at >= %s
              )
            ORDER BY j.last_seen_at DESC
            LIMIT %s
            """,
            (
                since,
                user_id,
                resume_id,
                parsed_at,
                settings.matching_batch_size,
            ),
        )
        jobs = [_job_from_row(row) for row in cur.fetchall()]

    created = 0
    for job in jobs:
        try:
            evaluation = evaluate_job_match(parsed_data, job)
            _save_match(
                user_id=user_id,
                job_id=job["id"],
                resume_id=resume_id,
                evaluation=evaluation,
            )
            created += 1
        except Exception:
            logger.warning(
                "Job matching failed for job %s; continuing",
                job["id"],
                exc_info=True,
            )
    return created


def match_jobs_for_discovery_run(discovery_run_id: str) -> int:
    """Evaluate a bounded batch of the run's jobs for its user.

    Returns the number of matches written. Individual job failures are logged
    and skipped so one bad AI response cannot discard the rest of the batch.
    """

    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT user_id, resume_id, created_at FROM job_discovery_runs WHERE id = %s",
            (discovery_run_id,),
        )
        run = cur.fetchone()

    if run is None or run[1] is None:
        logger.info("Discovery run %s has no user/resume to match", discovery_run_id)
        return 0

    user_id = str(run[0])
    resume_id = str(run[1])
    run_created_at = run[2]

    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT parsed_data, parsed_at FROM resumes WHERE id = %s AND user_id = %s",
            (resume_id, user_id),
        )
        resume = cur.fetchone()

    if resume is None or resume[1] is None:
        logger.info("Resume %s is not parsed; skipping job matching", resume_id)
        return 0

    parsed_data = _parse_parsed_data(resume[0])
    if not parsed_data:
        logger.info("Resume %s has no parsed data; skipping job matching", resume_id)
        return 0

    created = _evaluate_recent_jobs(
        user_id=user_id,
        resume_id=resume_id,
        parsed_data=parsed_data,
        parsed_at=resume[1],
        since=run_created_at,
    )

    if created:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE job_discovery_runs SET matches_created = matches_created + %s WHERE id = %s",
                (created, discovery_run_id),
            )
            conn.commit()

    logger.info("Discovery run %s produced %d job match(es)", discovery_run_id, created)
    return created


def match_jobs_for_user(user_id: str, *, since) -> int:
    """Match jobs seen since ``since`` against the user's newest parsed resume.

    Used by Gmail ingestion. Returns 0 when the user has no parsed resume yet;
    jobs are still stored, they simply are not scored.
    """

    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, parsed_data, parsed_at
            FROM resumes
            WHERE user_id = %s AND parse_status = 'COMPLETED' AND parsed_data IS NOT NULL
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (user_id,),
        )
        resume = cur.fetchone()

    if resume is None:
        logger.info("No parsed resume for this user; skipping job matching")
        return 0

    parsed_data = _parse_parsed_data(resume[1])
    if not parsed_data:
        return 0

    created = _evaluate_recent_jobs(
        user_id=user_id,
        resume_id=str(resume[0]),
        parsed_data=parsed_data,
        parsed_at=resume[2],
        since=since,
    )
    logger.info("Gmail sync produced %d job match(es)", created)
    return created
