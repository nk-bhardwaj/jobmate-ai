"""AI cover-letter generation grounded strictly in the user's resume.

The prompt carries only resume evidence and the job listing; the system prompt
forbids anything the resume does not support. Output is regenerated only when
the user explicitly asks for it — the draft is stored and edited by the user.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.ai import ai_client
from app.modules.jobs.query_generation import _collect_resume_evidence

logger = logging.getLogger(__name__)

MAX_COVER_LETTER_CHARS = 6_000

COVER_LETTER_SYSTEM_PROMPT = """\
You write a concise, professional cover letter for one job application.

Rules:
- Use only facts, skills, and experience supported by the resume evidence.
  Never invent employers, achievements, metrics, technologies, degrees, or
  qualifications that are not in the resume.
- Reference the job's title and company when given. Do not invent details about
  the company beyond what the listing states.
- Plain text only: no markdown, no bullet characters, no placeholders such as
  [Your Name]. If contact details are unknown, omit them.
- 3 to 5 short paragraphs, under 300 words, first person, warm but factual.
"""


class GeneratedCoverLetter(BaseModel):
    model_config = ConfigDict(extra="ignore")

    cover_letter: str = ""


def generate_cover_letter(*, resume_data: Any, job: dict) -> str:
    """Return a cover letter for ``job`` grounded in ``resume_data``."""

    evidence = _collect_resume_evidence(resume_data)
    if not evidence["skills"] and not evidence["job_titles"] and not evidence["summary"]:
        raise ValueError(
            "The parsed resume has no skills, experience, or summary to base a cover letter on"
        )

    job_evidence = {
        "title": job.get("title"),
        "company": job.get("company"),
        "location": job.get("location"),
        "employment_type": job.get("employment_type"),
        "description": (job.get("description") or "")[:4000],
    }
    prompt = (
        "Write a cover letter for the job below using only the resume evidence.\n\n"
        f"Resume evidence (JSON):\n{json.dumps(evidence, ensure_ascii=False, indent=2)}\n\n"
        f"Job (JSON):\n{json.dumps(job_evidence, ensure_ascii=False, indent=2)}"
    )

    result = ai_client.generate_structured(
        prompt,
        GeneratedCoverLetter,
        system=COVER_LETTER_SYSTEM_PROMPT,
        temperature=0.4,
    )
    text = result.cover_letter.replace("\r\n", "\n").strip()
    if not text:
        raise ValueError("The AI returned an empty cover letter")
    return text[:MAX_COVER_LETTER_CHARS]
