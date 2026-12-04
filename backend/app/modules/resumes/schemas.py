from pydantic import BaseModel, Field


class ResumeResponse(BaseModel):
    id: str
    user_id: str
    file_name: str
    description: str | None = None
    file_type: str
    file_size: int
    created_at: str
    updated_at: str


class ResumeListResponse(BaseModel):
    resumes: list[ResumeResponse]


class ResumeUpdateRequest(BaseModel):
    description: str | None = Field(default=None, max_length=1000)
