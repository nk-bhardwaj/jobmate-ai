"""Text extraction and lightweight structured parsing for resumes.

Supported formats:
    * PDF (text-based, via ``pypdf``)
    * DOCX (via ``python-docx``)

Legacy ``.doc`` files and OCR for scanned PDFs are intentionally not supported.
"""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import PurePath

from docx import Document
from pypdf import PdfReader

from app.ai import ai_client
from app.ai.exceptions import AIError
from app.modules.resumes.schemas import (
    EducationItem,
    ExperienceItem,
    ParsedResumeData,
    ProjectItem,
    ResumeExtraction,
)

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
LEGACY_DOC_MIME = "application/msword"

SUPPORTED_MIME_TYPES = {PDF_MIME, DOCX_MIME}
EXTENSION_TO_MIME = {
    ".pdf": PDF_MIME,
    ".docx": DOCX_MIME,
}

# A DOCX file is a ZIP container. These are the ZIP local-file/central-directory
# signatures that can legitimately appear at the start of an OOXML document.
_ZIP_MAGIC = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")


class ResumeParsingError(Exception):
    """Raised when a resume cannot be read or parsed."""


class UnsupportedResumeTypeError(ResumeParsingError, ValueError):
    """Raised when the uploaded document type is not supported."""


def resolve_document_type(file_type: str | None, file_name: str | None = None) -> str:
    """Resolve a MIME type to a supported canonical document type.

    Browsers occasionally send ``application/octet-stream`` for DOCX uploads, so
    a known file extension is used as a fallback when the declared type is
    generic or missing. A mismatch between a known extension and a known MIME
    type is rejected.
    """

    declared = (file_type or "").split(";", 1)[0].strip().lower()
    extension = PurePath(file_name or "").suffix.lower()

    if declared == LEGACY_DOC_MIME or extension == ".doc":
        raise UnsupportedResumeTypeError(
            "Legacy .doc files are not supported. Please upload a PDF or DOCX file."
        )

    extension_type = EXTENSION_TO_MIME.get(extension)

    if declared in SUPPORTED_MIME_TYPES:
        if extension_type is not None and extension_type != declared:
            raise UnsupportedResumeTypeError(
                f"File extension '{extension}' does not match declared type '{declared}'."
            )
        return declared

    if declared in ("", "application/octet-stream"):
        if extension_type is None:
            raise UnsupportedResumeTypeError(
                "Unable to determine file type. Please upload a PDF or DOCX file."
            )
        return extension_type

    raise UnsupportedResumeTypeError(
        f"Unsupported file type: {declared or 'unknown'}. Only PDF and DOCX are accepted."
    )


def validate_resume_file(
    content: bytes,
    declared_type: str | None,
    *,
    file_name: str | None = None,
    max_size: int = 10 * 1024 * 1024,
) -> str:
    """Validate a resume upload and return its canonical MIME type.

    Validation covers size, declared MIME type, file extension, and magic bytes.
    Raises :class:`UnsupportedResumeTypeError` on any validation failure.
    """

    if not content:
        raise UnsupportedResumeTypeError("Empty file")

    if len(content) > max_size:
        raise UnsupportedResumeTypeError(
            f"File size {len(content)} bytes exceeds limit of {max_size} bytes"
        )

    document_type = resolve_document_type(declared_type, file_name)

    if document_type == PDF_MIME:
        if not content.startswith(b"%PDF-"):
            raise UnsupportedResumeTypeError(
                f"File content does not match PDF format: declared '{declared_type}'"
            )
        return document_type

    if not content.startswith(_ZIP_MAGIC):
        raise UnsupportedResumeTypeError(
            f"File content does not match DOCX format: declared '{declared_type}'"
        )

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = set(archive.namelist())
    except zipfile.BadZipFile as exc:
        raise UnsupportedResumeTypeError("File content is not a valid DOCX archive") from exc

    if "word/document.xml" not in names:
        raise UnsupportedResumeTypeError("File content is not a valid DOCX document")

    return document_type


def extract_text_from_pdf(content: bytes) -> str:
    """Extract text from a PDF document. OCR is not attempted."""

    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            # Try the common empty-password case before giving up.
            reader.decrypt("")
        pages = [(page.extract_text() or "") for page in reader.pages]
    except Exception as exc:  # pypdf raises several format-specific exceptions
        raise ResumeParsingError(f"Failed to extract text from PDF: {exc}") from exc

    text = "\n".join(pages).strip()
    if not text:
        raise ResumeParsingError(
            "No extractable text found in PDF. Scanned PDFs requiring OCR are not supported."
        )
    return text


def extract_text_from_docx(content: bytes) -> str:
    """Extract text from a DOCX document, including table cell content."""

    try:
        document = Document(io.BytesIO(content))
    except Exception as exc:
        raise ResumeParsingError(f"Failed to read DOCX document: {exc}") from exc

    parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))

    text = "\n".join(parts).strip()
    if not text:
        raise ResumeParsingError("No extractable text found in DOCX document.")
    return text


def extract_text(content: bytes, file_type: str | None, file_name: str | None = None) -> str:
    """Extract plain text from a supported resume document."""

    document_type = resolve_document_type(file_type, file_name)
    if document_type == PDF_MIME:
        return extract_text_from_pdf(content)
    return extract_text_from_docx(content)


_SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "summary": (
        "summary",
        "professional summary",
        "profile",
        "professional profile",
        "objective",
        "career objective",
        "about",
        "about me",
    ),
    "skills": (
        "skills",
        "skill set",
        "skills summary",
        "professional skills",
        "technical skills",
        "core skills",
        "key skills",
        "core competencies",
        "competencies",
        "areas of expertise",
        "expertise",
        "proficiencies",
        "technical proficiencies",
        "technical expertise",
        "technologies",
        "tools",
        "toolkit",
        "software",
        "software skills",
        "skills and abilities",
        "skills & abilities",
    ),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "work history",
        "career history",
    ),
    "education": (
        "education",
        "academic background",
        "academic history",
        "qualifications",
    ),
    "certifications": (
        "certifications",
        "certificates",
        "certification",
        "licenses",
        "licenses and certifications",
    ),
    "languages": ("languages", "language proficiency", "spoken languages"),
    "projects": ("projects", "personal projects", "selected projects", "side projects"),
}

_SECTION_LOOKUP = {
    alias: section for section, aliases in _SECTION_ALIASES.items() for alias in aliases
}

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.\-]?)?(?:\(?\d{2,4}\)?[\s.\-]?){2,4}\d{2,4}")
_URL_RE = re.compile(r"(?:https?://|www\.)[^\s|,;]+", re.IGNORECASE)
_LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/[^\s|,;]+", re.IGNORECASE)
_GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[^\s|,;]+", re.IGNORECASE)

_DATE_TOKEN = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|"
    r"Dec(?:ember)?)\.?\s*\d{2,4}|\d{1,2}/\d{2,4}|\d{4}"
)
_DATE_RANGE_RE = re.compile(
    rf"({_DATE_TOKEN})\s*(?:-|\u2013|\u2014|to)\s*({_DATE_TOKEN}|present|current|now)",
    re.IGNORECASE,
)
_DEGREE_RE = re.compile(
    r"\b(?:bachelor|master|associate|doctor|ph\.?d|mba|b\.?s\.?|m\.?s\.?|"
    r"b\.?a\.?|m\.?a\.?|b\.?tech|m\.?tech|diploma|certificate)\b",
    re.IGNORECASE,
)
_INSTITUTION_RE = re.compile(
    r"\b(?:university|college|institute|school|academy|polytechnic)\b", re.IGNORECASE
)

_KNOWN_SKILLS = (
    # Software / data
    "python",
    "java",
    "javascript",
    "typescript",
    "c++",
    "c#",
    "go",
    "rust",
    "ruby",
    "php",
    "sql",
    "postgresql",
    "mysql",
    "mongodb",
    "redis",
    "fastapi",
    "django",
    "flask",
    "react",
    "next.js",
    "node.js",
    "docker",
    "kubernetes",
    "aws",
    "azure",
    "gcp",
    "git",
    "linux",
    "machine learning",
    "data analysis",
    "data visualization",
    "tableau",
    "power bi",
    "excel",
    "microsoft office",
    "google analytics",
    "seo",
    "salesforce",
    "hubspot",
    "figma",
    "photoshop",
    "autocad",
    # Business / operations
    "project management",
    "program management",
    "product management",
    "agile",
    "scrum",
    "kanban",
    "lean",
    "six sigma",
    "quality assurance",
    "supply chain",
    "logistics",
    "inventory management",
    "operations management",
    "business analysis",
    "financial analysis",
    "financial reporting",
    "accounting",
    "bookkeeping",
    "quickbooks",
    "budgeting",
    "forecasting",
    "risk management",
    "contract negotiation",
    "procurement",
    "human resources",
    "recruiting",
    "payroll",
    # Sales / marketing / customer
    "sales",
    "business development",
    "account management",
    "customer service",
    "customer success",
    "client relations",
    "marketing",
    "digital marketing",
    "content marketing",
    "social media marketing",
    "email marketing",
    "brand management",
    "market research",
    "copywriting",
    "crm",
    # Healthcare
    "patient care",
    "patient assessment",
    "nursing",
    "phlebotomy",
    "medication administration",
    "electronic health records",
    "ehr",
    "medical coding",
    "medical billing",
    "hipaa",
    "cpr",
    "first aid",
    "clinical research",
    # Education / social services
    "teaching",
    "curriculum development",
    "lesson planning",
    "classroom management",
    "student assessment",
    "special education",
    "counseling",
    "case management",
    "social work",
    # Legal / administrative
    "legal research",
    "legal writing",
    "litigation",
    "compliance",
    "paralegal",
    "data entry",
    "scheduling",
    "office administration",
    # Trades / engineering
    "welding",
    "cnc",
    "machining",
    "electrical",
    "plumbing",
    "hvac",
    "construction",
    "blueprint reading",
    "quality control",
    "maintenance",
    # Soft / transferable skills
    "leadership",
    "communication",
    "teamwork",
    "problem solving",
    "critical thinking",
    "time management",
    "negotiation",
    "presentation",
    "training",
    "mentoring",
    "conflict resolution",
    "decision making",
)

_INLINE_SKILL_PATTERNS = (
    re.compile(
        r"^(?:skills?|technical skills?|core skills?|key skills?|competencies|"
        r"areas? of expertise|expertise|proficiencies?|technologies|tools|software)"
        r"\s*[:\-]\s*(.+)$",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:proficient|experienced|skilled|competent|strong)\s+(?:in|with)\s+(.+)$",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:knowledge|familiarity|expertise)\s+(?:of|in|with)\s+(.+)$",
        re.IGNORECASE,
    ),
)


def _clean_line(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip()


def _normalize_heading(value: str) -> str:
    return re.sub(r"[^a-z ]", "", value.lower()).strip()


def _split_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"header": []}
    current = "header"

    for raw_line in text.splitlines():
        line = _clean_line(raw_line)
        if not line:
            sections.setdefault(current, []).append("")
            continue

        section: str | None = None
        inline_value: str | None = None

        if ":" in line:
            prefix, value = line.split(":", 1)
            normalized_prefix = _normalize_heading(prefix)
            if len(prefix.split()) <= 4 and normalized_prefix in _SECTION_LOOKUP:
                section = _SECTION_LOOKUP[normalized_prefix]
                inline_value = value.strip()

        if section is None:
            normalized_line = _normalize_heading(line)
            if len(line) <= 60 and normalized_line in _SECTION_LOOKUP:
                section = _SECTION_LOOKUP[normalized_line]

        if section is not None:
            current = section
            sections.setdefault(current, [])
            if inline_value:
                sections[current].append(inline_value)
            continue

        sections.setdefault(current, []).append(line)

    return sections


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        cleaned = value.strip(" .-\u2013\u2014\u2022\u00b7|\t")
        cleaned = re.sub(r"^(?:and|or|&)\s+", "", cleaned, flags=re.IGNORECASE)
        if not cleaned:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


def _extract_email(text: str) -> str | None:
    match = _EMAIL_RE.search(text)
    return match.group(0).strip() if match else None


def _extract_phone(text: str) -> str | None:
    for match in _PHONE_RE.finditer(text[:4000]):
        candidate = match.group(0).strip()
        digits = re.sub(r"\D", "", candidate)
        if 10 <= len(digits) <= 15:
            return candidate
    return None


def _extract_name(header_lines: list[str]) -> str | None:
    for line in header_lines[:15]:
        candidate = _clean_line(line)
        if not candidate or len(candidate) > 80:
            continue
        lowered = candidate.lower()
        if any(token in lowered for token in ("@", "http", "linkedin", "github")):
            continue
        if _normalize_heading(candidate) in _SECTION_LOOKUP:
            continue
        if re.search(r"\d", candidate):
            continue
        words = candidate.split()
        if 1 < len(words) <= 5 and not candidate.endswith(":"):
            return candidate.title() if candidate.isupper() else candidate
    return None


def _extract_location(text: str) -> str | None:
    """Best-effort location extraction from a contact line."""

    for line in text.splitlines()[:12]:
        cleaned = _clean_line(line)
        if not cleaned or len(cleaned) > 120:
            continue
        if any(token in cleaned.lower() for token in ("@", "http", "linkedin", "github")):
            continue
        parts = [part.strip() for part in cleaned.split("|") if part.strip()]
        for part in parts:
            if re.fullmatch(r"[A-Za-z .'\-]+,\s*[A-Za-z .'\-]{2,}", part):
                return part
    return None


def _extract_urls(text: str) -> tuple[str | None, str | None, str | None]:
    linkedin_match = _LINKEDIN_RE.search(text)
    github_match = _GITHUB_RE.search(text)
    linkedin = linkedin_match.group(0).strip() if linkedin_match else None
    github = github_match.group(0).strip() if github_match else None

    website = None
    for match in _URL_RE.finditer(text):
        url = match.group(0).strip()
        lowered = url.lower()
        if "linkedin.com" in lowered or "github.com" in lowered:
            continue
        website = url
        break

    return linkedin, github, website


def _section_lines(sections: dict[str, list[str]], name: str) -> list[str]:
    return [_clean_line(line) for line in sections.get(name, []) if _clean_line(line)]


def _extract_summary(sections: dict[str, list[str]]) -> str | None:
    lines = _section_lines(sections, "summary")
    if not lines:
        header = _section_lines(sections, "header")
        lines = [line for line in header[1:] if len(line) >= 40][:1]

    summary = " ".join(lines).strip()
    return summary[:2000] or None


def _split_list_values(lines: list[str]) -> list[str]:
    values: list[str] = []
    for line in lines:
        cleaned = line.strip().lstrip("\u2022-*\u2013\u2014 ").strip()
        if not cleaned:
            continue
        if ":" in cleaned:
            prefix, remainder = cleaned.split(":", 1)
            if len(prefix.split()) <= 4:
                cleaned = remainder.strip()
        values.extend(re.split(r"[,;|/\u2022\u00b7\t]+|\s{2,}", cleaned))
    return _dedupe(values)


def _is_skill_value(value: str) -> bool:
    """Reject sentence fragments/contact details when extracting skills."""

    if not value or len(value) > 60:
        return False
    if re.search(r"\d{4}", value):
        return False
    if any(token in value.lower() for token in ("@", "http", "www.", "linkedin", "github")):
        return False
    return len(value.split()) <= 6


def _extract_inline_skills(text: str) -> list[str]:
    """Extract skills from inline phrases such as "Proficient in Excel, SQL"."""

    found: list[str] = []
    for raw_line in text.splitlines():
        line = _clean_line(raw_line)
        if not line:
            continue
        for pattern in _INLINE_SKILL_PATTERNS:
            match = pattern.search(line)
            if match:
                values = _split_list_values([match.group(1)])
                found.extend(value for value in values if _is_skill_value(value))
                break
    return _dedupe(found)


def _extract_skills(sections: dict[str, list[str]], text: str) -> list[str]:
    section_values = _split_list_values(_section_lines(sections, "skills"))
    skills = [value for value in section_values if _is_skill_value(value)]
    if skills:
        return skills

    inline_skills = _extract_inline_skills(text)
    if inline_skills:
        return inline_skills

    lowered = text.lower()
    found = []
    for skill in _KNOWN_SKILLS:
        match = re.search(rf"(?<![a-z0-9]){re.escape(skill)}(?![a-z0-9])", lowered)
        if match:
            found.append(match.group(0))
    return _dedupe(found)


def _group_entries(lines: list[str]) -> list[list[str]]:
    entries: list[list[str]] = []
    current: list[str] = []

    for line in lines:
        if not line:
            if current:
                entries.append(current)
                current = []
            continue

        looks_like_header = bool(_DATE_RANGE_RE.search(line)) or bool(
            re.search(r"\s+(?:at|@)\s+", line, re.IGNORECASE)
        )
        if looks_like_header and current:
            if len(current) == 1 and not _DATE_RANGE_RE.search(current[0]):
                current.append(line)
            else:
                entries.append(current)
                current = [line]
        else:
            current.append(line)

    if current:
        entries.append(current)
    return entries


def _split_date_range(value: str) -> tuple[str | None, str | None]:
    match = _DATE_RANGE_RE.search(value)
    if not match:
        return None, None
    return match.group(1).strip(), match.group(2).strip()


def _split_header(value: str) -> list[str]:
    cleaned = _DATE_RANGE_RE.sub("", value).strip(" -\u2013\u2014|,;")
    parts = [
        part.strip()
        for part in re.split(
            r"\s*[|\u2022\u00b7]\s*|\s+[\u2013\u2014]\s+|\s+-\s+|\s+(?:at|@)\s+",
            cleaned,
            flags=re.IGNORECASE,
        )
        if part.strip()
    ]
    if len(parts) == 1 and "," in cleaned:
        parts = [part.strip() for part in cleaned.split(",") if part.strip()]
    return parts


def _extract_experience(sections: dict[str, list[str]]) -> list[ExperienceItem]:
    lines = _section_lines(sections, "experience")
    if not lines:
        return []

    items: list[ExperienceItem] = []
    for entry in _group_entries(lines):
        header = entry[0]
        parts = _split_header(header)
        start_date, end_date = _split_date_range(header)
        description = "\n".join(entry[1:]).strip() or None

        if not parts:
            parts = [header]

        items.append(
            ExperienceItem(
                title=parts[0] or None,
                company=parts[1] if len(parts) > 1 else None,
                location=parts[2] if len(parts) > 2 else None,
                start_date=start_date,
                end_date=end_date,
                description=description,
            )
        )

    return items


def _extract_education(sections: dict[str, list[str]]) -> list[EducationItem]:
    lines = _section_lines(sections, "education")
    if not lines:
        return []

    items: list[EducationItem] = []
    for entry in _group_entries(lines):
        joined = " ".join(entry)
        start_date, end_date = _split_date_range(joined)

        degree_line = next((line for line in entry if _DEGREE_RE.search(line)), None)
        institution_line = next((line for line in entry if _INSTITUTION_RE.search(line)), None)

        degree = degree_line
        field_of_study = None
        if degree_line and re.search(r"\bin\b", degree_line, re.IGNORECASE):
            degree, field_of_study = re.split(
                r"\bin\b", degree_line, maxsplit=1, flags=re.IGNORECASE
            )
            degree = degree.strip(" ,-")
            field_of_study = field_of_study.strip(" ,-")

        institution = institution_line
        if institution is None and len(entry) > 1:
            institution = next((line for line in entry if line != degree_line), None)

        description = (
            "\n".join(line for line in entry if line not in {degree_line, institution_line}).strip()
            or None
        )

        items.append(
            EducationItem(
                institution=institution,
                degree=degree,
                field_of_study=field_of_study,
                start_date=start_date,
                end_date=end_date,
                description=description,
            )
        )

    return items


def _extract_projects(sections: dict[str, list[str]]) -> list[ProjectItem]:
    lines = _section_lines(sections, "projects")
    if not lines:
        return []

    items: list[ProjectItem] = []
    for entry in _group_entries(lines):
        name = entry[0]
        description_lines = entry[1:]
        technologies: list[str] = []

        for line in description_lines:
            if re.match(r"^(?:tech(?:nologies)?|stack)\s*:", line, re.IGNORECASE):
                _, value = line.split(":", 1)
                technologies = _dedupe(re.split(r"[,;|/\u2022\u00b7]+", value))

        description = (
            "\n".join(
                line
                for line in description_lines
                if not re.match(r"^(?:tech(?:nologies)?|stack)\s*:", line, re.IGNORECASE)
            ).strip()
            or None
        )

        items.append(
            ProjectItem(
                name=name,
                description=description,
                technologies=technologies,
            )
        )

    return items


def parse_resume_text_heuristic(text: str) -> ParsedResumeData:
    """Parse raw resume text using deterministic, rule-based extraction.

    This helper is retained as a utility and for tests. Production resume
    parsing uses the AI-backed :func:`parse_resume_text`. It handles common
    resume layouts and returns ``None``/empty values for fields that cannot be
    identified confidently.
    """

    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        raise ResumeParsingError("Resume contains no text to parse")

    sections = _split_sections(normalized)
    header_lines = _section_lines(sections, "header")
    linkedin, github, website = _extract_urls(normalized)

    return ParsedResumeData(
        name=_extract_name(header_lines),
        email=_extract_email(normalized),
        phone=_extract_phone(normalized),
        location=_extract_location(normalized),
        linkedin=linkedin,
        github=github,
        website=website,
        summary=_extract_summary(sections),
        skills=_extract_skills(sections, normalized),
        experience=_extract_experience(sections),
        education=_extract_education(sections),
        certifications=_split_list_values(_section_lines(sections, "certifications")),
        languages=_split_list_values(_section_lines(sections, "languages")),
        projects=_extract_projects(sections),
        raw_text=normalized[:100_000],
    )


_RESUME_EXTRACTION_SYSTEM_PROMPT = """\
You are a precise resume information extraction system. Extract structured data \
from the resume text provided by the user.

Rules:
- Extract only information explicitly stated in the resume. Never invent, infer, \
or exaggerate qualifications, employers, dates, titles, or contact details.
- Use null for a missing scalar field and an empty array for a missing list field.
- Preserve dates and names exactly as written when possible.
- "skills" must contain individual skills, tools, technologies, or competencies, \
not full sentences.
- "experience" must contain one item per role, with a concise description of the \
responsibilities and achievements for that role.
- "education" must contain one item per qualification.
- "projects" must contain one item per project, including technologies only when \
they are explicitly listed.
- "certifications" and "languages" must contain only items explicitly listed.
- Do not place contact details or the entire resume text in the summary.
- Return only the JSON object requested by the schema.
"""


def _build_resume_extraction_prompt(text: str) -> str:
    return (
        "Extract structured resume data from the text below. The text is "
        "delimited by <resume> tags.\n\n"
        f"<resume>\n{text}\n</resume>"
    )


def parse_resume_text(text: str) -> ParsedResumeData:
    """Extract validated structured data from resume text using the AI module.

    The centralized AI client performs the extraction and the result is
    validated with the shared Pydantic schema. AI failures are surfaced as
    :class:`ResumeParsingError` so the parsing service can record a ``FAILED``
    status instead of silently falling back to a lower-quality parser.
    """

    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        raise ResumeParsingError("Resume contains no text to parse")

    truncated = normalized[:100_000]

    try:
        extraction = ai_client.generate_structured(
            _build_resume_extraction_prompt(truncated),
            ResumeExtraction,
            system=_RESUME_EXTRACTION_SYSTEM_PROMPT,
            temperature=0.0,
        )
    except AIError as exc:
        raise ResumeParsingError(f"AI resume extraction failed: {exc}") from exc

    return ParsedResumeData(**extraction.model_dump(), raw_text=truncated)
