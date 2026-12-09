"""Shared normalization helpers for job provider adapters."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from html.parser import HTMLParser

from app.modules.jobs.schemas import EmploymentType, SalaryPeriod

EMPLOYMENT_TYPE_MAP: dict[str, EmploymentType] = {
    "full time": EmploymentType.FULL_TIME,
    "full-time": EmploymentType.FULL_TIME,
    "full_time": EmploymentType.FULL_TIME,
    "part time": EmploymentType.PART_TIME,
    "part-time": EmploymentType.PART_TIME,
    "part_time": EmploymentType.PART_TIME,
    "contractor": EmploymentType.CONTRACT,
    "contract": EmploymentType.CONTRACT,
    "intern": EmploymentType.INTERNSHIP,
    "internship": EmploymentType.INTERNSHIP,
    "temporary": EmploymentType.TEMPORARY,
    "apprentice": EmploymentType.APPRENTICESHIP,
    "apprenticeship": EmploymentType.APPRENTICESHIP,
}

SALARY_PERIOD_MAP: dict[str, SalaryPeriod] = {
    "annual": SalaryPeriod.YEAR,
    "year": SalaryPeriod.YEAR,
    "yearly": SalaryPeriod.YEAR,
    "monthly": SalaryPeriod.MONTH,
    "month": SalaryPeriod.MONTH,
    "weekly": SalaryPeriod.WEEK,
    "week": SalaryPeriod.WEEK,
    "daily": SalaryPeriod.DAY,
    "day": SalaryPeriod.DAY,
    "hourly": SalaryPeriod.HOUR,
    "hour": SalaryPeriod.HOUR,
}

_BLOCK_TAGS = {"br", "p", "div", "li", "ul", "ol", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}

_WHITESPACE_RE = re.compile(r"[ \t]+")


def map_employment_type(value: object) -> EmploymentType:
    if not isinstance(value, str):
        return EmploymentType.OTHER
    return EMPLOYMENT_TYPE_MAP.get(value.strip().lower(), EmploymentType.OTHER)


def map_salary_period(value: object) -> SalaryPeriod | None:
    if not isinstance(value, str):
        return None
    return SALARY_PERIOD_MAP.get(value.strip().lower())


def to_int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = int(value)
    return number if number >= 0 else None


def to_float(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if number >= 0 else None


def to_datetime(value: object) -> datetime | None:
    """Parse provider dates: unix timestamps (Himalayas) or ISO 8601 (Jobicy)."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        if not isinstance(value, str) or not value.strip():
            return None
        try:
            parsed = datetime.fromisoformat(value.strip())
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    try:
        return datetime.fromtimestamp(value, tz=UTC)
    except (OverflowError, OSError, ValueError):
        return None


class _HTMLTextExtractor(HTMLParser):
    """Strip HTML tags, keeping newlines for block tags."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def text(self) -> str:
        lines = [_WHITESPACE_RE.sub(" ", part).strip() for part in self._parts]
        return "\n".join(line for line in lines if line)


def extract_html_text(html: str) -> str | None:
    """Convert an HTML description to plain text; ``None`` when empty or malformed."""

    extractor = _HTMLTextExtractor()
    try:
        extractor.feed(html)
    except Exception:  # malformed HTML must not break a page of results
        return None
    return extractor.text() or None
