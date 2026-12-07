"""Jobicy (https://jobicy.com) job provider adapter.

The public Jobs API requires no API key:

    GET https://jobicy.com/api/jobs?tag=<query>&count=<n>

Documented behaviour (https://jobicy.com/jobs-rss-feed):
    * The feed contains listings published in the last 7 days (newest first
      with the default ``order=newest``).
    * Pagination is cursor-based: pass the response's ``nextCursor`` as
      ``cursor`` on the next request; stop when ``nextCursor`` is ``null``.
      There is no page number and no total count.
    * Keyword search goes in ``tag`` (2-140 characters; comma separates OR
      alternatives).
    * Without a commercial API key, ``url`` is always the Jobicy listing URL;
      the original ATS application link is not available.
"""

from __future__ import annotations

import logging

import httpx
from pydantic import ValidationError

from app.modules.jobs.providers.base import JobPage, JobProvider, JobProviderError
from app.modules.jobs.providers.common import (
    extract_html_text,
    map_employment_type,
    map_salary_period,
    to_datetime,
    to_float,
)
from app.modules.jobs.schemas import NormalizedJob

logger = logging.getLogger(__name__)

PROVIDER_NAME = "jobicy"

SEARCH_URL = "https://jobicy.com/api/jobs"

# Documented limits (https://jobicy.com/jobs-rss-feed)
_TAG_MIN_LENGTH = 2
_TAG_MAX_LENGTH = 140
_COUNT_MIN = 1
_COUNT_MAX = 100


class JobicyProvider(JobProvider):
    """Adapter for the public Jobicy Jobs API (no key required)."""

    name = PROVIDER_NAME

    def __init__(self, client: httpx.Client | None = None, timeout: float = 30.0) -> None:
        self._client = client or httpx.Client(timeout=timeout)

    def search_jobs(
        self,
        query: str,
        *,
        page: int = 1,
        cursor: str | None = None,
        geo: str | None = None,
        industry: str | None = None,
        count: int | None = None,
        order: str | None = None,
    ) -> JobPage:
        """Fetch one page of Jobicy results for ``query``.

        ``query`` maps to the documented ``tag`` parameter. Jobicy paginates
        with cursors, so ``page`` is accepted for interface compatibility and
        ignored; pass ``cursor=<JobPage.next_cursor>`` to continue a
        traversal. Only documented parameters are sent.
        """

        tag = query.strip()
        if len(tag) < _TAG_MIN_LENGTH:
            raise JobProviderError(
                f"Jobicy tag must be at least {_TAG_MIN_LENGTH} characters, got {len(tag)}"
            )
        if len(tag) > _TAG_MAX_LENGTH:
            raise JobProviderError(
                f"Jobicy tag must be at most {_TAG_MAX_LENGTH} characters, got {len(tag)}"
            )
        if count is not None and not (_COUNT_MIN <= count <= _COUNT_MAX):
            raise JobProviderError(
                f"Jobicy count must be between {_COUNT_MIN} and {_COUNT_MAX}, got {count}"
            )

        # Only documented parameters are sent (tag, count, cursor, geo,
        # industry, order).
        params: dict[str, object] = {"tag": tag}
        if count is not None:
            params["count"] = count
        if cursor:
            params["cursor"] = cursor
        if geo:
            params["geo"] = geo
        if industry:
            params["industry"] = industry
        if order:
            params["order"] = order

        try:
            response = self._client.get(SEARCH_URL, params=params)
        except httpx.HTTPError as exc:
            raise JobProviderError(f"Jobicy request failed: {exc}") from exc

        if response.status_code != 200:
            raise JobProviderError(f"Jobicy returned HTTP {response.status_code}")

        try:
            payload = response.json()
            raw_jobs = payload["jobs"]
            if not isinstance(raw_jobs, list):
                raise ValueError("'jobs' is not a list")
            if payload.get("success") is False:
                raise ValueError(f"error: {payload.get('error')}")
        except (ValueError, KeyError, TypeError) as exc:
            raise JobProviderError(f"Jobicy returned an unprocessable response: {exc}") from exc

        jobs: list[NormalizedJob] = []
        for index, record in enumerate(raw_jobs):
            job = self._normalize_record(record)
            if job is not None:
                jobs.append(job)
            else:
                logger.warning("Skipping malformed Jobicy job record at index %d", index)

        next_cursor = payload.get("nextCursor")
        next_cursor = next_cursor if isinstance(next_cursor, str) and next_cursor else None

        has_more_raw = payload.get("hasMore")
        has_more = bool(has_more_raw) if isinstance(has_more_raw, bool) else next_cursor is not None

        return JobPage(jobs=jobs, has_more=has_more, next_cursor=next_cursor)

    def close(self) -> None:
        self._client.close()

    def _normalize_record(self, record: object) -> NormalizedJob | None:
        if not isinstance(record, dict):
            return None

        raw: dict[str, object] = record

        # The provider-issued numeric listing ID is the stable dedup key.
        job_id = raw.get("id")
        if isinstance(job_id, bool) or not isinstance(job_id, (int, float)) or job_id <= 0:
            return None
        external_id = str(int(job_id))

        title = raw.get("jobTitle")
        if not isinstance(title, str) or not title.strip():
            return None

        listing_url = raw.get("url")
        if not isinstance(listing_url, str) or not listing_url.strip():
            return None

        job_type_slugs = raw.get("jobTypeSlugs")
        job_type = raw.get("jobType")
        employment_label: object = None
        if isinstance(job_type_slugs, list) and job_type_slugs:
            employment_label = job_type_slugs[0]
        elif isinstance(job_type, list) and job_type:
            employment_label = job_type[0]

        description_html = raw.get("jobDescription")
        description: str | None = None
        if isinstance(description_html, str) and description_html.strip():
            text = extract_html_text(description_html)
            if text is None:
                logger.warning("Failed to parse Jobicy job HTML description")
            else:
                # Keep the record if the HTML is huge; raw preserves the full text.
                description = text[:20_000] or None
        if description is None:
            excerpt = raw.get("jobExcerpt")
            if isinstance(excerpt, str) and excerpt.strip():
                description = excerpt.strip()[:20_000] or None

        currency = raw.get("salaryCurrency")
        currency = currency if isinstance(currency, str) and 3 <= len(currency) <= 8 else None

        salary_period = map_salary_period(raw.get("salaryPeriod"))
        salary_min = to_float(raw.get("salaryMin"))
        salary_max = to_float(raw.get("salaryMax"))
        # NormalizedJob requires a period whenever a value is present; drop the
        # values (raw keeps them) instead of storing an inconsistent row.
        if salary_min is None and salary_max is None:
            salary_period = None
        elif salary_period is None:
            salary_min = None
            salary_max = None

        try:
            return NormalizedJob(
                provider=PROVIDER_NAME,
                external_id=external_id,
                title=title.strip(),
                company=raw.get("companyName") if isinstance(raw.get("companyName"), str) else None,
                location=raw.get("jobGeo") if isinstance(raw.get("jobGeo"), str) else None,
                description=description,
                employment_type=map_employment_type(employment_label),
                salary_min=salary_min,
                salary_max=salary_max,
                currency=currency,
                salary_period=salary_period,
                application_url=listing_url.strip(),
                posted_at=to_datetime(raw.get("pubDate")),
                raw=raw,  # type: ignore[arg-type]
            )
        except ValidationError:
            # One record over a field limit (e.g. a 500-char title) must not
            # discard the whole page; raw keeps the original for debugging.
            logger.warning("Skipping un-normalizable Jobicy job record: %s", external_id)
            return None
