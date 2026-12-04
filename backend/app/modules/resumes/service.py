import contextlib
from datetime import UTC, datetime

import httpx

from app.core.config import settings
from app.core.database import get_db_connection
from app.modules.resumes.parse_service import ResumeParsingService
from app.modules.resumes.parsing import (
    DOCX_MIME,
    ResumeParsingError,
    validate_resume_file,
)


class StorageResult:
    def __init__(self, success: bool, path: str | None, error: str | None) -> None:
        self.success = success
        self.path = path
        self.error = error


class StorageClient:
    """Minimal Supabase Storage REST API client.

    Uses the service_role key for private bucket operations.
    All paths are user-owned and kept private; no public URLs are generated.
    """

    def __init__(self) -> None:
        self._base_url = (settings.supabase_url or "").rstrip("/")
        self._key = settings.supabase_service_role_key
        self._bucket = "resumes"
        self._client = httpx.Client(timeout=60.0)

    def _auth_headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._key}",
            "apikey": self._key or "",
        }

    def upload(self, path: str, content: bytes, content_type: str) -> StorageResult:
        """Upload content to the private bucket at the given path."""
        url = f"{self._base_url}/storage/v1/object/{self._bucket}/{path}"
        headers = {**self._auth_headers(), "Content-Type": content_type}
        response = self._client.put(url, content=content, headers=headers)
        if response.status_code not in (200, 201):
            return StorageResult(
                success=False,
                path=None,
                error=f"Storage upload failed: {response.status_code} {response.text}",
            )
        return StorageResult(success=True, path=path, error=None)

    def delete(self, path: str) -> StorageResult:
        """Delete an object from the private bucket."""
        url = f"{self._base_url}/storage/v1/object/{self._bucket}/{path}"
        headers = self._auth_headers()
        response = self._client.delete(url, headers=headers)
        if response.status_code not in (200, 204):
            return StorageResult(
                success=False,
                path=None,
                error=f"Storage delete failed: {response.status_code} {response.text}",
            )
        return StorageResult(success=True, path=path, error=None)

    def download(self, path: str) -> StorageResult:
        """Download an object from the private bucket, returning raw bytes."""
        url = f"{self._base_url}/storage/v1/object/{self._bucket}/{path}"
        headers = self._auth_headers()
        response = self._client.get(url, headers=headers)
        if response.status_code not in (200,):
            return StorageResult(
                success=False,
                path=None,
                error=f"Storage download failed: {response.status_code} {response.text}",
            )
        return StorageResult(success=True, path=response.content, error=None)

    def close(self) -> None:
        self._client.close()


storage_client = StorageClient()


def _validate_resume_file(
    content: bytes,
    declared_type: str,
    max_size: int = 10 * 1024 * 1024,
    file_name: str | None = None,
) -> str:
    """Validate resume file: type, size, extension, and magic bytes.

    Raises ``ValueError`` on failure and returns the canonical MIME type.
    """
    try:
        return validate_resume_file(
            content,
            declared_type,
            file_name=file_name,
            max_size=max_size,
        )
    except ResumeParsingError as exc:
        raise ValueError(str(exc)) from exc


def _generate_storage_path(
    user_id: str, original_filename: str, file_type: str | None = None
) -> str:
    """Generate a safe, unique storage path using user ID and UUID.

    Format: ``{user_id}/{uuid}.{ext}`` — never trusts the original filename.
    """
    import uuid

    _, ext = (
        original_filename.rsplit(".", 1) if "." in original_filename else (original_filename, "")
    )
    safe_ext = ext.lower()
    if safe_ext not in ("pdf", "docx"):
        safe_ext = "docx" if file_type == DOCX_MIME else "pdf"
    unique_name = f"{uuid.uuid4()}.{safe_ext}"
    return f"{user_id}/{unique_name}"


def _row_to_dict(row) -> dict | None:
    if row is None:
        return None
    parse_status = row[9] if len(row) > 9 else "PENDING"
    parse_error = row[10] if len(row) > 10 else None
    parsed_at = row[11] if len(row) > 11 else None
    return {
        "id": str(row[0]),
        "user_id": str(row[1]),
        "file_name": row[2],
        "storage_path": row[3],
        "file_type": row[4],
        "file_size": row[5],
        "description": row[6],
        "created_at": row[7].isoformat() if row[7] else None,
        "updated_at": row[8].isoformat() if row[8] else None,
        "parse_status": parse_status,
        "parse_error": parse_error,
        "parsed_at": parsed_at.isoformat() if parsed_at else None,
    }


class ResumeService:
    """Business logic for resume upload and management."""

    def __init__(self) -> None:
        self._storage = storage_client
        self._parser = ResumeParsingService(self._storage)

    def upload_resume(
        self,
        user_id: str,
        file_name: str,
        content: bytes,
        file_type: str,
        description: str | None = None,
    ) -> dict:
        """Upload a resume and persist metadata.

        Returns dict with resume metadata (including DB-generated ID and
        ``parse_status=PENDING``). Raises ValueError on validation failure.
        Raises RuntimeError on storage or database failure.
        """
        # Validate the file and normalise its MIME type.
        file_type = _validate_resume_file(
            content, file_type, max_size=10 * 1024 * 1024, file_name=file_name
        )

        # Generate safe storage path
        storage_path = _generate_storage_path(user_id, file_name, file_type)

        # Upload to Supabase Storage
        storage_result = self._storage.upload(
            path=storage_path,
            content=content,
            content_type=file_type,
        )
        if not storage_result.success:
            raise RuntimeError(storage_result.error)

        # Compute timestamps
        now_iso = datetime.now(UTC).isoformat()

        # Persist metadata in PostgreSQL. New resumes start in PENDING so the
        # background parser can pick them up after the response is sent.
        try:
            with get_db_connection() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO resumes (
                        id, user_id, file_name, storage_path, file_type, file_size,
                        description, created_at, updated_at, parse_status
                    )
                    VALUES (gen_random_uuid(), %s, %s, %s, %s, %s, %s, %s, %s, 'PENDING')
                    RETURNING id, user_id, file_name, storage_path, file_type, file_size,
                              description, created_at, updated_at, parse_status,
                              parse_error, parsed_at
                    """,
                    (
                        user_id,
                        file_name,
                        storage_path,
                        file_type,
                        len(content),
                        description,
                        now_iso,
                        now_iso,
                    ),
                )
                row = cur.fetchone()
                conn.commit()
        except Exception as e:
            # Best effort: clean up the uploaded file from storage since DB insert failed
            with contextlib.suppress(Exception):
                self._storage.delete(storage_path)
            raise RuntimeError(f"Failed to save resume metadata: {e}") from e

        return _row_to_dict(row)

    def parse_resume(self, resume_id: str) -> dict | None:
        """Run the shared parsing service for a resume (background-task safe)."""
        return self._parser.parse_resume(resume_id)

    def request_parse(self, user_id: str, resume_id: str) -> dict:
        """Queue a manual parse/retry for an owned resume."""
        return self._parser.request_parse(user_id, resume_id)

    def get_parsed_resume(self, user_id: str, resume_id: str) -> dict:
        """Return parsing status and structured data for an owned resume."""
        return self._parser.get_parsed_resume(user_id, resume_id)

    def recover_incomplete_jobs(self) -> list[str]:
        """Return parsing jobs that should be re-queued after startup."""
        return self._parser.recover_incomplete_jobs()

    def list_resumes(self, user_id: str) -> list[dict]:
        """List all resumes belonging to the authenticated user."""
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, user_id, file_name, storage_path, file_type, file_size,
                       description, created_at, updated_at, parse_status,
                       parse_error, parsed_at
                FROM resumes
                WHERE user_id = %s
                ORDER BY created_at DESC
                """,
                (user_id,),
            )
            rows = cur.fetchall()

        return [_row_to_dict(row) for row in rows]

    def get_resume(self, user_id: str, resume_id: str) -> dict:
        """Retrieve metadata for a specific resume. Raises ValueError if not found or not owned."""
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, user_id, file_name, storage_path, file_type, file_size,
                       description, created_at, updated_at, parse_status,
                       parse_error, parsed_at
                FROM resumes
                WHERE id = %s AND user_id = %s
                """,
                (resume_id, user_id),
            )
            row = cur.fetchone()

        if row is None:
            raise ValueError("Resume not found or access denied")

        return _row_to_dict(row)

    def update_description(self, user_id: str, resume_id: str, description: str | None) -> dict:
        """Update resume description. description can be a string or None (to clear it)."""
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE resumes
                SET description = %s, updated_at = now()
                WHERE id = %s AND user_id = %s
                RETURNING id, user_id, file_name, storage_path, file_type, file_size,
                          description, created_at, updated_at, parse_status,
                          parse_error, parsed_at
                """,
                (description, resume_id, user_id),
            )
            row = cur.fetchone()
            conn.commit()

        if row is None:
            raise ValueError("Resume not found or access denied")

        return _row_to_dict(row)

    def delete_resume(self, user_id: str, resume_id: str) -> None:
        """Delete a resume: remove file from storage first, then DB metadata.

        Order: storage first, then DB. If storage delete fails, DB record stays.
        If DB delete fails after storage delete, there's an orphaned file.
        """
        # Fetch the storage path first
        resume_meta = self.get_resume(user_id, resume_id)

        storage_path = resume_meta["storage_path"]

        # Delete from storage
        storage_result = self._storage.delete(path=storage_path)
        if not storage_result.success:
            # Storage delete failed — leave DB record intact, propagate error
            raise RuntimeError(f"Failed to delete file from storage: {storage_result.error}")

        # Delete from database
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "DELETE FROM resumes WHERE id = %s AND user_id = %s",
                (resume_id, user_id),
            )
            conn.commit()

    def close(self) -> None:
        self._storage.close()


resume_service = ResumeService()
