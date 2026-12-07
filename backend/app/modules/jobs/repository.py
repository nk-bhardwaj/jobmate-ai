"""Persistence for normalized jobs with provider-level deduplication.

Storage is PostgreSQL-only (no ORM). The dedup key is ``(provider,
external_id)`` — one shared row per provider listing. Repeated fetches of the
same listing never create duplicates:

* ``first_seen_at`` is only set on insert (column default) and preserved on
  updates.
* ``last_seen_at`` is refreshed on every fetch.
* ``raw`` is replaced with the latest provider payload.
* Nullable fields use ``COALESCE(EXCLUDED.x, jobs.x)`` so a later response
  that omits a value (or carries null) does not erase previously stored data.
* NOT NULL fields (``title``, ``employment_type``, ``application_url``) are
  always overwritten — a re-fetched listing reports them, and the latest
  value is the current truth.

Insert/update counts come from ``RETURNING (xmax = 0)``: a row physically
created by the upsert statement has ``xmax = 0``, a row taken by the conflict
path has a non-zero ``xmax``. That avoids fragile reliance on row counts.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from psycopg.types.json import Jsonb

from app.core.database import get_db_connection
from app.modules.jobs.schemas import NormalizedJob

# Update policy: COALESCE keeps stored nullable data when a later provider
# response omits it; last_seen_at always refreshes; first_seen_at is untouched
# (only the INSERT default sets it).
_UPSERT_QUERY = """
INSERT INTO jobs (
    provider, external_id, title, company, location, description,
    employment_type, salary_min, salary_max, currency, salary_period,
    application_url, posted_at, raw
) VALUES (
    %(provider)s, %(external_id)s, %(title)s, %(company)s, %(location)s,
    %(description)s, %(employment_type)s, %(salary_min)s, %(salary_max)s,
    %(currency)s, %(salary_period)s, %(application_url)s, %(posted_at)s, %(raw)s
)
ON CONFLICT (provider, external_id) DO UPDATE SET
    title = EXCLUDED.title,
    company = COALESCE(EXCLUDED.company, jobs.company),
    location = COALESCE(EXCLUDED.location, jobs.location),
    description = COALESCE(EXCLUDED.description, jobs.description),
    employment_type = EXCLUDED.employment_type,
    salary_min = COALESCE(EXCLUDED.salary_min, jobs.salary_min),
    salary_max = COALESCE(EXCLUDED.salary_max, jobs.salary_max),
    currency = COALESCE(EXCLUDED.currency, jobs.currency),
    salary_period = COALESCE(EXCLUDED.salary_period, jobs.salary_period),
    application_url = EXCLUDED.application_url,
    posted_at = COALESCE(EXCLUDED.posted_at, jobs.posted_at),
    raw = EXCLUDED.raw,
    last_seen_at = now()
RETURNING id, (xmax = 0) AS inserted
"""


@dataclass(frozen=True)
class JobStorageStats:
    """Outcome of a storage batch."""

    inserted: int = 0
    updated: int = 0
    skipped: int = 0

    @property
    def stored(self) -> int:
        return self.inserted + self.updated


def _job_params(job: NormalizedJob) -> dict[str, object]:
    return {
        "provider": job.provider,
        "external_id": job.external_id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "description": job.description,
        "employment_type": job.employment_type.value,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "currency": job.currency,
        "salary_period": job.salary_period.value if job.salary_period else None,
        "application_url": job.application_url,
        "posted_at": job.posted_at,
        "raw": Jsonb(job.raw),
    }


class JobRepository:
    """Stores NormalizedJob records in the shared ``jobs`` table."""

    def store_job(self, job: NormalizedJob) -> JobStorageStats:
        """Store a single job and return the insert/update outcome."""

        return self.store_jobs([job])

    def store_jobs(self, jobs: Iterable[NormalizedJob]) -> JobStorageStats:
        """Upsert a batch of jobs, deduplicating within the batch.

        Duplicate ``(provider, external_id)`` pairs inside one batch are
        stored once (first occurrence wins) and counted as ``skipped``.
        Database errors propagate to the caller.
        """

        seen: set[tuple[str, str]] = set()
        batch: list[NormalizedJob] = []
        skipped = 0
        for job in jobs:
            key = (job.provider, job.external_id)
            if key in seen:
                skipped += 1
                continue
            seen.add(key)
            batch.append(job)

        if not batch:
            return JobStorageStats(skipped=skipped)

        inserted = 0
        updated = 0
        with get_db_connection() as conn, conn.cursor() as cur:
            for job in batch:
                cur.execute(_UPSERT_QUERY, _job_params(job))
                row = cur.fetchone()
                if row is None:  # pragma: no cover - RETURNING always yields a row
                    continue
                if row[1]:
                    inserted += 1
                else:
                    updated += 1
            conn.commit()

        return JobStorageStats(inserted=inserted, updated=updated, skipped=skipped)


job_repository = JobRepository()
