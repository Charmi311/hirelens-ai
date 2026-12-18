import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models.resume import Resume
from app.models.user import User
from app.schemas.resume import ResumeExtractionResponse
from app.services.parser_service import extract_resume_from_path
from app.services.skill_service import reconcile_user_skills_from_resumes
from app.services.storage_service import (
    allocate_user_storage_path,
    compute_sha256,
    get_max_upload_bytes,
    read_upload_chunks,
    safe_delete_file,
    sanitize_display_filename,
    validate_declared_mime,
    validate_resume_content,
    write_bytes_exclusively,
)

logger = logging.getLogger(__name__)


async def upload_resume(db: AsyncSession, user: User, file: UploadFile) -> Resume:
    """Validate, securely store, and persist an uploaded PDF or DOCX resume."""
    display_name, ext = sanitize_display_filename(file.filename)
    mime_type = validate_declared_mime(file.content_type, ext)
    raw_bytes = await read_upload_chunks(file, max_bytes=get_max_upload_bytes())
    validate_resume_content(raw_bytes, ext)

    content_hash = compute_sha256(raw_bytes)
    target_path: Path = allocate_user_storage_path(user.id, ext)
    write_bytes_exclusively(target_path, raw_bytes)

    resume = Resume(
        user_id=user.id,
        original_filename=display_name,
        storage_path=str(target_path),
        mime_type=mime_type,
        file_size_bytes=len(raw_bytes),
        content_hash=content_hash,
    )

    try:
        db.add(resume)
        await db.commit()
        await db.refresh(resume)
        return resume
    except Exception:
        await db.rollback()
        cleaned = safe_delete_file(target_path)
        if not cleaned:
            logger.error("Orphaned file cleanup failed after DB rollback: %s", target_path)
        raise


async def list_user_resumes(db: AsyncSession, user_id: uuid.UUID) -> list[Resume]:
    """Return all resumes owned by the authenticated user, newest first."""
    stmt = (
        select(Resume)
        .where(Resume.user_id == user_id)
        .order_by(Resume.uploaded_at.desc())
    )
    result = await db.scalars(stmt)
    return list(result.all())


async def get_user_resume(db: AsyncSession, user_id: uuid.UUID, resume_id: uuid.UUID) -> Resume:
    """Retrieve a single resume strictly owned by the authenticated user."""
    resume = await db.scalar(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    if not resume:
        raise AppError(
            message="Resume not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="resume_not_found",
        )
    return resume


async def delete_user_resume(
    db: AsyncSession,
    user_id: uuid.UUID,
    resume_id: uuid.UUID,
) -> uuid.UUID:
    """Delete a user's resume record from PostgreSQL and remove its file on disk."""
    resume = await get_user_resume(db, user_id, resume_id)
    storage_path = resume.storage_path

    try:
        await db.delete(resume)
        await db.flush()
        await reconcile_user_skills_from_resumes(db, user_id)
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    if not safe_delete_file(storage_path):
        logger.warning(
            "Resume %s removed from database, but disk cleanup failed.",
            resume_id,
        )
    return resume_id


async def extract_resume_text(
    db: AsyncSession,
    user_id: uuid.UUID,
    resume_id: uuid.UUID,
) -> ResumeExtractionResponse:
    """Extract readable text from an owner-verified stored resume and persist on success."""
    resume = await get_user_resume(db, user_id, resume_id)
    result = extract_resume_from_path(resume.storage_path)

    extracted_at: datetime | None = None
    if result.status == "extracted":
        resume.extracted_text = result.text
        try:
            await db.commit()
            await db.refresh(resume)
        except Exception:
            await db.rollback()
            raise
        extracted_at = datetime.now(UTC)

    return ResumeExtractionResponse(
        resume_id=resume.id,
        extraction_status=result.status,
        extracted_char_count=result.char_count,
        extracted_at=extracted_at,
        message=result.message,
    )
