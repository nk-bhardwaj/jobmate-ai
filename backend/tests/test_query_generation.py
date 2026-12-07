from unittest.mock import patch

import pytest

from app.ai.exceptions import AIRequestError
from app.modules.jobs.query_generation import (
    MAX_JOB_TITLES,
    MAX_SKILL_QUERIES,
    GeneratedSearchQueries,
    InsufficientResumeDataError,
    generate_search_queries,
)
from app.modules.resumes.schemas import ExperienceItem, ParsedResumeData

RESUME_DICT = {
    "name": "Jane Doe",
    "email": "jane@example.com",
    "phone": "+1 (555) 123-4567",
    "location": "Bengaluru, India",
    "summary": "Backend engineer with 6 years of experience building APIs.",
    "skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
    "experience": [
        {"title": "Senior Backend Engineer", "company": "Acme Corp"},
        {"title": "Backend Engineer", "company": "Beta Inc"},
    ],
}


def _resume_object() -> ParsedResumeData:
    return ParsedResumeData(
        name=RESUME_DICT["name"],
        email=RESUME_DICT["email"],
        location=RESUME_DICT["location"],
        summary=RESUME_DICT["summary"],
        skills=RESUME_DICT["skills"],
        experience=[ExperienceItem(**item) for item in RESUME_DICT["experience"]],
    )


def test_generate_search_queries_sends_evidence_and_uses_ai():
    with patch(
        "app.modules.jobs.query_generation.ai_client.generate_structured",
        return_value=GeneratedSearchQueries(
            job_titles=["Backend Engineer"],
            skill_queries=["Python", "FastAPI"],
        ),
    ) as generate:
        result = generate_search_queries(RESUME_DICT)

    assert result.job_titles == ["Backend Engineer"]
    assert result.skill_queries == ["Python", "FastAPI"]

    (args, kwargs) = generate.call_args
    assert args[1] is GeneratedSearchQueries
    prompt = args[0]
    system = kwargs["system"]
    # Evidence is present in the prompt.
    assert "Python" in prompt
    assert "Senior Backend Engineer" in prompt
    assert "Backend engineer with 6 years" in prompt
    # Contact/location details must never be used as search evidence.
    assert "jane@example.com" not in prompt
    assert "Bengaluru" not in prompt
    assert "+1 (555)" not in prompt
    # Deterministic, evidence-bound generation.
    assert kwargs["temperature"] == 0.0
    assert "Never invent" in system


def test_generate_search_queries_accepts_resume_model_instance():
    with patch(
        "app.modules.jobs.query_generation.ai_client.generate_structured",
        return_value=GeneratedSearchQueries(
            job_titles=["Backend Engineer"], skill_queries=["Python"]
        ),
    ) as generate:
        generate_search_queries(_resume_object())

    prompt = generate.call_args.args[0]
    assert "Senior Backend Engineer" in prompt
    assert "Python" in prompt


def test_generate_search_queries_raises_on_empty_resume_without_ai_call():
    empty = {
        "name": None,
        "summary": None,
        "skills": [],
        "experience": [],
    }

    with (
        patch("app.modules.jobs.query_generation.ai_client.generate_structured") as generate,
        pytest.raises(InsufficientResumeDataError, match="no skills, job titles, or summary"),
    ):
        generate_search_queries(empty)

    generate.assert_not_called()


def test_generate_search_queries_normalizes_dedupes_and_caps():
    raw = GeneratedSearchQueries(
        job_titles=[
            "Backend Engineer",
            "backend engineer",  # case-insensitive duplicate
            " Software Engineer ",  # needs whitespace normalization
            *[f"Title {i}" for i in range(30)],
        ],
        skill_queries=[
            "Python",
            "python",  # case-insensitive duplicate
            *[f"Skill {i}" for i in range(30)],
        ],
    )
    # Exercise the schema-level normalization/dedup/cap path directly.
    normalized = GeneratedSearchQueries.model_validate(raw.model_dump())

    assert normalized.job_titles[:3] == [
        "Backend Engineer",
        "Software Engineer",
        "Title 0",
    ]
    assert len(normalized.job_titles) == MAX_JOB_TITLES
    assert normalized.skill_queries[:2] == ["Python", "Skill 0"]
    assert len(normalized.skill_queries) == MAX_SKILL_QUERIES


def test_generate_search_queries_drops_non_string_items():
    normalized = GeneratedSearchQueries.model_validate(
        {"job_titles": ["Backend Engineer", 42, None, ""], "skill_queries": ["Python"]}
    )

    assert normalized.job_titles == ["Backend Engineer"]


def test_generate_search_queries_raises_when_ai_returns_nothing():
    with (
        patch(
            "app.modules.jobs.query_generation.ai_client.generate_structured",
            return_value=GeneratedSearchQueries(),
        ),
        pytest.raises(InsufficientResumeDataError, match="no useful search queries"),
    ):
        generate_search_queries(RESUME_DICT)


def test_generate_search_queries_propagates_ai_errors():
    with (
        patch(
            "app.modules.jobs.query_generation.ai_client.generate_structured",
            side_effect=AIRequestError("provider unavailable"),
        ),
        pytest.raises(AIRequestError, match="provider unavailable"),
    ):
        generate_search_queries(RESUME_DICT)


def test_generate_search_queries_ignores_missing_optional_fields():
    sparse = {"name": "Only Name", "skills": ["SQL"], "experience": None}

    with patch(
        "app.modules.jobs.query_generation.ai_client.generate_structured",
        return_value=GeneratedSearchQueries(job_titles=["Data Analyst"], skill_queries=["SQL"]),
    ) as generate:
        result = generate_search_queries(sparse)

    assert result.skill_queries == ["SQL"]
    prompt = generate.call_args.args[0]
    assert "SQL" in prompt
    assert "Only Name" in prompt
