from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse

from app.modules.resumes.schemas import (
    ResumeListResponse,
    ResumeResponse,
    ResumeUpdateRequest,
)
from app.modules.resumes.service import ResumeService

router = APIRouter(tags=["Resumes"])


_resume_service = ResumeService()


def _get_service() -> ResumeService:
    return _resume_service


def _get_require_auth():
    from app.core.middleware import require_auth

    return require_auth


@router.post("", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    description: str | None = Form(None),
    user_id: str = Depends(_get_require_auth()),
    service: ResumeService = Depends(_get_service),
):
    """Upload a PDF resume.

    - Validates file type (must be PDF), size (max 10 MB), and magic bytes.
    - Stores file in private Supabase Storage bucket.
    - Persists metadata in PostgreSQL.
    """
    content = await file.read()

    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    file_type = file.content_type or "application/pdf"

    try:
        data = service.upload_resume(
            user_id=user_id,
            file_name=file.filename or "resume.pdf",
            content=content,
            file_type=file_type,
            description=description,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e

    return ResumeResponse(**data)


@router.get("", response_model=ResumeListResponse)
async def list_resumes(
    user_id: str = Depends(_get_require_auth()),
    service: ResumeService = Depends(_get_service),
):
    """List all resumes belonging to the authenticated user."""
    resumes_data = service.list_resumes(user_id)
    return ResumeListResponse(resumes=[ResumeResponse(**r) for r in resumes_data])


@router.get("/{resume_id}", response_model=ResumeResponse)
async def get_resume(
    resume_id: str,
    user_id: str = Depends(_get_require_auth()),
    service: ResumeService = Depends(_get_service),
):
    """Retrieve metadata for a specific resume."""
    try:
        data = service.get_resume(user_id, resume_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    return ResumeResponse(**data)


@router.patch("/{resume_id}", response_model=ResumeResponse)
async def update_resume(
    resume_id: str,
    payload: ResumeUpdateRequest,
    user_id: str = Depends(_get_require_auth()),
    service: ResumeService = Depends(_get_service),
):
    """Update resume metadata (currently only description)."""
    try:
        data = service.update_description(user_id, resume_id, payload.description)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    return ResumeResponse(**data)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resume(
    resume_id: str,
    user_id: str = Depends(_get_require_auth()),
    service: ResumeService = Depends(_get_service),
):
    """Delete a resume (storage file + DB metadata)."""
    try:
        service.delete_resume(user_id, resume_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e

    return


@router.get("/{resume_id}/download", response_class=StreamingResponse)
async def download_resume(
    resume_id: str,
    user_id: str = Depends(_get_require_auth()),
    service: ResumeService = Depends(_get_service),
):
    """Download a resume PDF from private Supabase Storage."""
    try:
        meta = service.get_resume(user_id, resume_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    # Download from Supabase Storage
    storage_result = service._storage.download(meta["storage_path"])
    if not storage_result.success:
        raise HTTPException(status_code=502, detail="Failed to download from storage")

    # Stream the file back to the client
    headers = {"Content-Disposition": f'inline; filename="{meta["file_name"]}"'}
    return StreamingResponse(
        iter([storage_result.path.encode() if isinstance(storage_result.path, str) else storage_result.path]),
        media_type=meta["file_type"],
        headers=headers,
    )
