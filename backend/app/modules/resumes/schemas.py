from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, computed_field


class ParseStatus(StrEnum):
    """Lifecycle states for resume parsing."""

    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ExperienceItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    company: str | None = None
    title: str | None = None
    location: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    description: str | None = None


class EducationItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    institution: str | None = None
    degree: str | None = None
    field_of_study: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    description: str | None = None


class ProjectItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str | None = None
    description: str | None = None
    technologies: list[str] = Field(default_factory=list)


class ResumeExtraction(BaseModel):
    """Structured resume fields produced by AI extraction.

    ``raw_text`` is intentionally excluded: it is added by the application
    after extraction so the model does not waste tokens repeating the input.
    """

    model_config = ConfigDict(extra="ignore")

    name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    linkedin: str | None = None
    github: str | None = None
    website: str | None = None
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)


class ParsedResumeData(ResumeExtraction):
    """Structured information extracted from a resume document."""

    raw_text: str = ""


class ResumeResponse(BaseModel):
    id: str
    user_id: str
    file_name: str
    description: str | None = None
    file_type: str
    file_size: int
    created_at: str
    updated_at: str
    parse_status: str = ParseStatus.PENDING.value
    parse_error: str | None = None
    parsed_at: str | None = None


class ResumeListResponse(BaseModel):
    resumes: list[ResumeResponse]


class ResumeUpdateRequest(BaseModel):
    description: str | None = Field(default=None, max_length=1000)


class ParsedResumeResponse(BaseModel):
    """Parsing status and structured resume data.

    ``parse_status``/``parse_error``/``parse_attempts`` are read-only aliases
    for the database column names, kept alongside the shorter API names.
    """

    resume_id: str
    status: ParseStatus
    parsed_data: ParsedResumeData | None = None
    error: str | None = None
    parsed_at: str | None = None
    attempts: int = 0

    @computed_field
    @property
    def parse_status(self) -> ParseStatus:
        return self.status

    @computed_field
    @property
    def parse_error(self) -> str | None:
        return self.error

    @computed_field
    @property
    def parse_attempts(self) -> int:
        return self.attempts
