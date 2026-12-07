"""AI-powered, provider-neutral job search query generation.

Turns a user's parsed resume into a bounded set of target job titles and
skill-based search queries. Output is provider-neutral: it contains no
provider-specific parameters, so the same result can drive any provider
adapter. Location and remote preferences are intentionally NOT derived here —
those come from explicit user preferences when available.

This module only generates queries. It does not fetch jobs, touch the
database, or schedule work.
"""

from __future__ import annotations

import json
import logging
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator, model_validator

from app.ai import ai_client

logger = logging.getLogger(__name__)

# Bounding caps keep the downstream provider fan-out predictable.
MAX_JOB_TITLES = 8
MAX_SKILL_QUERIES = 12

QUERY_GENERATION_SYSTEM_PROMPT = """\
You generate job search queries for a job board aggregator.

Rules:
- Use only evidence present in the provided resume data. Never invent skills,
  experience, qualifications, seniority, or job preferences that are not stated.
- Job titles must be realistic, broad target roles a recruiter would index —
  not only the candidate's exact historical titles. Generalize sensibly (e.g.
  "Senior Backend Engineer" -> also "Backend Engineer", "Software Engineer").
- Skill queries must be single skills, tools, or technologies from the resume,
  phrased as a short search term. Do not combine many unrelated skills into one
  phrase.
- Keep every phrase concise (ideally under 10 words) and avoid near-duplicate
  phrasing across and within the lists.
- Do not include location, remote, salary, or company information.
- If the resume is too thin to produce useful queries, return empty arrays.
"""


def _drop_non_strings(values: Any) -> Any:
    """AI JSON can contain garbage entries; drop them before type validation."""

    if not isinstance(values, list):
        return values
    return [value for value in values if isinstance(value, str)]


class GeneratedSearchQueries(BaseModel):
    """Provider-neutral search queries generated from a parsed resume.

    Arrays are normalized (whitespace-collapsed, non-strings dropped),
    deduplicated case-insensitively, and bounded.
    """

    model_config = ConfigDict(extra="ignore")

    job_titles: Annotated[list[str], BeforeValidator(_drop_non_strings)] = Field(
        default_factory=list
    )
    skill_queries: Annotated[list[str], BeforeValidator(_drop_non_strings)] = Field(
        default_factory=list
    )

    @field_validator("job_titles", "skill_queries")
    @classmethod
    def _normalize_phrases(cls, values: list[str]) -> list[str]:
        return [
            phrase for phrase in (" ".join(value.split()).strip() for value in values) if phrase
        ]

    @model_validator(mode="after")
    def _dedupe_and_cap(self) -> GeneratedSearchQueries:
        self.job_titles = _dedupe_bounded(self.job_titles, MAX_JOB_TITLES)
        self.skill_queries = _dedupe_bounded(self.skill_queries, MAX_SKILL_QUERIES)
        return self


class InsufficientResumeDataError(Exception):
    """Raised when the resume lacks evidence for useful search queries."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


def _dedupe_bounded(phrases: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for phrase in phrases:
        key = phrase.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(phrase)
        if len(result) >= limit:
            break
    return result


def _collect_resume_evidence(presume: Any) -> dict[str, Any]:
    """Extract only the evidence fields used for query generation.

    Accepts a ``ParsedResumeData`` instance (attribute access) or the plain
    dict stored in the database ``parsed_data`` column. Location and contact
    details are deliberately excluded: they must never drive search queries.
    """

    def get(attr: str) -> Any:
        if isinstance(presume, dict):
            return presume.get(attr)
        return getattr(presume, attr, None)

    def as_str(value: Any) -> str | None:
        return value if isinstance(value, str) and value.strip() else None

    skills: list[str] = []
    raw_skills = get("skills")
    if isinstance(raw_skills, list):
        skills = [s for s in (as_str(item) for item in raw_skills) if s]

    titles: list[str] = []
    raw_experience = get("experience")
    if isinstance(raw_experience, list):
        for item in raw_experience:
            title = None
            if isinstance(item, dict):
                title = as_str(item.get("title"))
            elif item is not None:
                title = as_str(getattr(item, "title", None))
            if title:
                titles.append(title)

    return {
        "name": as_str(get("name")),
        "summary": as_str(get("summary")),
        "skills": skills,
        "job_titles": titles,
    }


def generate_search_queries(presume: Any) -> GeneratedSearchQueries:
    """Generate provider-neutral search queries from parsed resume data.

    Args:
        presume: A ``ParsedResumeData`` instance or the dict stored in the
            database ``parsed_data`` column.

    Raises:
        InsufficientResumeDataError: If the resume has no usable evidence, or
            the AI returns no queries.
        AIError: Propagated from the AI client on provider/structured errors.
    """

    evidence = _collect_resume_evidence(presume)

    # Guard against obviously empty input before spending an AI call.
    if not evidence["skills"] and not evidence["job_titles"] and not evidence["summary"]:
        raise InsufficientResumeDataError(
            "Resume contains no skills, job titles, or summary to generate search queries"
        )

    prompt = (
        "Generate job search queries for the candidate described by the resume "
        "evidence below.\n\n"
        f"Resume evidence (JSON):\n{json.dumps(evidence, ensure_ascii=False, indent=2)}\n\n"
        "Return job_titles and skill_queries arrays."
    )

    result = ai_client.generate_structured(
        prompt,
        GeneratedSearchQueries,
        system=QUERY_GENERATION_SYSTEM_PROMPT,
        temperature=0.0,
    )

    if not result.job_titles and not result.skill_queries:
        raise InsufficientResumeDataError("AI returned no useful search queries for this resume")

    logger.debug(
        "Generated %d job title(s) and %d skill quer(y/ies) from resume evidence",
        len(result.job_titles),
        len(result.skill_queries),
    )
    return result
