"""Himalayas (https://himalayas.app) job provider adapter.

The public search API requires no API key:

    GET https://himalayas.app/jobs/api/search?q=<query>&page=<n>

Documented parameters: ``q`` (search query), ``page`` (1-based, 20 jobs per
page), ``country`` (e.g. ``IN``), ``sort`` (e.g. ``recent``). The API documents
in-band (response ``comments``) that search uses page pagination with no
cursor; only those parameters are used here.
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
    to_int,
)
from app.modules.jobs.schemas import NormalizedJob

logger = logging.getLogger(__name__)

PROVIDER_NAME = "himalayas"

SEARCH_URL = "https://himalayas.app/jobs/api/search"


class HimalayasProvider(JobProvider):
    """Adapter for the public Himalayas search API (no key required)."""

    name = PROVIDER_NAME

    def __init__(self, client: httpx.Client | None = None, timeout: float = 30.0) -> None:
        self._client = client or httpx.Client(timeout=timeout)

    def search_jobs(
        self,
        query: str,
        *,
        page: int = 1,
        country: str | None = None,
        sort: str | None = None,
    ) -> JobPage:
        """Fetch one page of Himalayas search results for ``query``.

        Only the provider's documented parameters are sent: ``q``, ``page``,
        ``country`` and ``sort``.
        """

        if page < 1:
            raise JobProviderError(f"Himalayas page must be >= 1, got {page}")

        # Only documented parameters are sent (q, page, country, sort).
        params: dict[str, object] = {"q": query, "page": page}
        if country:
            params["country"] = country
        if sort:
            params["sort"] = sort

        try:
            response = self._client.get(SEARCH_URL, params=params)
        except httpx.HTTPError as exc:
            raise JobProviderError(f"Himalayas request failed: {exc}") from exc

        if response.status_code != 200:
            raise JobProviderError(f"Himalayas returned HTTP {response.status_code}")

        try:
            payload = response.json()
            raw_jobs = payload["jobs"]
            if not isinstance(raw_jobs, list):
                raise ValueError("'jobs' is not a list")
        except (ValueError, KeyError, TypeError) as exc:
            raise JobProviderError(f"Himalayas returned an unprocessable response: {exc}") from exc

        jobs: list[NormalizedJob] = []
        for index, record in enumerate(raw_jobs):
            job = self._normalize_record(record)
            if job is not None:
                jobs.append(job)
            else:
                logger.warning("Skipping malformed Himalayas job record at index %d", index)

        total_count = to_int(payload.get("totalCount"))
        offset = to_int(payload.get("offset")) or 0
        has_more = total_count is not None and offset + len(raw_jobs) < total_count

        return JobPage(jobs=jobs, total_count=total_count, has_more=has_more)

    def close(self) -> None:
        self._client.close()

    def _normalize_record(self, record: object) -> NormalizedJob | None:
        if not isinstance(record, dict):
            return None

        raw: dict[str, object] = record

        guid = raw.get("guid")
        application_link = raw.get("applicationLink")
        title = raw.get("title")

        if not isinstance(title, str) or not title.strip():
            return None
        # The canonical guid is the dedup key; fall back to the application
        # link (also a canonical himalayas.app URL) when guid is absent.
        external_id = guid if isinstance(guid, str) and guid.strip() else application_link
        if not isinstance(external_id, str) or not external_id.strip():
            return None

        location_restrictions = raw.get("locationRestrictions")
        location: str | None = None
        if isinstance(location_restrictions, list):
            items = [
                str(item).strip()
                for item in location_restrictions
                if isinstance(item, (str, int, float)) and str(item).strip()
            ]
            if items:
                # Some listings restrict to dozens of countries; cap the display
                # instead of storing an unbounded (or 300+-char) location.
                if len(items) > 5:
                    location = f"{', '.join(items[:5])} (+{len(items) - 5} more)"
                else:
                    location = ", ".join(items)

        description_html = raw.get("description")
        description: str | None = None
        if isinstance(description_html, str) and description_html.strip():
            text = extract_html_text(description_html)
            if text is None:
                logger.warning("Failed to parse Himalayas job HTML description")
            else:
                # Keep the record if the HTML is huge; raw preserves the full text.
                description = text[:20_000] or None

        currency = raw.get("currency")
        currency = currency if isinstance(currency, str) and 3 <= len(currency) <= 8 else None

        salary_period = map_salary_period(raw.get("salaryPeriod"))
        salary_min = to_float(raw.get("minSalary"))
        salary_max = to_float(raw.get("maxSalary"))
        # NormalizedJob requires a period whenever a value is present; drop the
        # values (raw keeps them) instead of storing an inconsistent row.
        if salary_min is None and salary_max is None:
            salary_period = None
        elif salary_period is None:
            salary_min = None
            salary_max = None

        application_url = (
            application_link
            if isinstance(application_link, str) and application_link.strip()
            else None
        )
        if application_url is None:
            return None

        try:
            return NormalizedJob(
                provider=PROVIDER_NAME,
                external_id=external_id.strip(),
                title=title.strip(),
                company=raw.get("companyName") if isinstance(raw.get("companyName"), str) else None,
                location=location or None,
                description=description,
                employment_type=map_employment_type(raw.get("employmentType")),
                salary_min=salary_min,
                salary_max=salary_max,
                currency=currency,
                salary_period=salary_period,
                application_url=application_url.strip(),
                posted_at=to_datetime(raw.get("pubDate")),
                raw=raw,  # type: ignore[arg-type]
            )
        except ValidationError:
            # One record over a field limit (e.g. a 500-char title) must not
            # discard the whole page; raw keeps the original for debugging.
            logger.warning("Skipping un-normalizable Himalayas job record: %r", guid)
            return None
