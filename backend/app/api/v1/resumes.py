import uuid

from fastapi import APIRouter, Depends, File, Header, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.user import User
from app.schemas.resume import (
    ResumeAIFeedbackResponse,
    ResumeAnalysisListResponse,
    ResumeDeleteResponse,
    ResumeExtractionResponse,
    ResumeListResponse,
    ResumeOut,
    ResumeScoreResponse,
    ResumeSkillExtractionResponse,
    ResumeSkillListResponse,
)
from app.services.ai_feedback_service import generate_and_persist_ai_feedback
from app.services.resume_service import (
    delete_user_resume,
    extract_resume_text,
    get_user_resume,
    list_user_resumes,
    upload_resume,
)
from app.services.scoring_service import (
    get_latest_resume_analysis,
    list_resume_analyses,
    score_and_persist_resume,
)
from app.services.skill_service import extract_and_persist_resume_skills, get_resume_skills
from app.services.storage_service import get_max_upload_bytes

router = APIRouter(prefix="/resumes", tags=["Resumes"])

MULTIPART_ENVELOPE_OVERHEAD_BYTES = 256 * 1024


def validate_content_length(content_length: int | None = Header(default=None)) -> None:
    """Reject clearly oversized upload requests before reading the request body."""
    if content_length is None:
        return
    max_allowed = get_max_upload_bytes() + MULTIPART_ENVELOPE_OVERHEAD_BYTES
    if content_length > max_allowed:
        raise AppError(
            message=f"Request exceeds maximum allowed upload size of "
            f"{get_settings().MAX_UPLOAD_SIZE_MB} MB.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            code="payload_too_large",
        )


@router.post(
    "/upload",
    response_model=ResumeOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(validate_content_length)],
)
@limiter.limit("10/minute")
async def upload_resume_endpoint(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeOut:
    resume = await upload_resume(db=db, user=current_user, file=file)
    return ResumeOut.model_validate(resume)


@router.get("", response_model=ResumeListResponse)
@limiter.limit("30/minute")
async def list_resumes_endpoint(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeListResponse:
    items = await list_user_resumes(db=db, user_id=current_user.id)
    return ResumeListResponse(
        items=[ResumeOut.model_validate(item) for item in items],
        total=len(items),
    )


@router.get("/{resume_id}", response_model=ResumeOut)
@limiter.limit("30/minute")
async def get_resume_endpoint(
    request: Request,
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeOut:
    resume = await get_user_resume(db=db, user_id=current_user.id, resume_id=resume_id)
    return ResumeOut.model_validate(resume)


@router.delete("/{resume_id}", response_model=ResumeDeleteResponse)
@limiter.limit("20/minute")
async def delete_resume_endpoint(
    request: Request,
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeDeleteResponse:
    deleted_id = await delete_user_resume(db=db, user_id=current_user.id, resume_id=resume_id)
    return ResumeDeleteResponse(id=deleted_id, message="Resume deleted successfully.")


@router.post("/{resume_id}/extract", response_model=ResumeExtractionResponse)
@limiter.limit("20/minute")
async def extract_resume_endpoint(
    request: Request,
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeExtractionResponse:
    return await extract_resume_text(db=db, user_id=current_user.id, resume_id=resume_id)


@router.post("/{resume_id}/extract-skills", response_model=ResumeSkillExtractionResponse)
@limiter.limit("20/minute")
async def extract_resume_skills_endpoint(
    request: Request,
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeSkillExtractionResponse:
    return await extract_and_persist_resume_skills(
        db=db,
        user_id=current_user.id,
        resume_id=resume_id,
    )


@router.get("/{resume_id}/skills", response_model=ResumeSkillListResponse)
@limiter.limit("30/minute")
async def get_resume_skills_endpoint(
    request: Request,
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeSkillListResponse:
    return await get_resume_skills(db=db, user_id=current_user.id, resume_id=resume_id)


@router.post("/{resume_id}/score", response_model=ResumeScoreResponse)
@limiter.limit("20/minute")
async def score_resume_endpoint(
    request: Request,
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeScoreResponse:
    return await score_and_persist_resume(db=db, user_id=current_user.id, resume_id=resume_id)


@router.get("/{resume_id}/analyses", response_model=ResumeAnalysisListResponse)
@limiter.limit("30/minute")
async def list_resume_analyses_endpoint(
    request: Request,
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeAnalysisListResponse:
    return await list_resume_analyses(db=db, user_id=current_user.id, resume_id=resume_id)


@router.get("/{resume_id}/analyses/latest", response_model=ResumeScoreResponse)
@limiter.limit("30/minute")
async def get_latest_resume_analysis_endpoint(
    request: Request,
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeScoreResponse:
    return await get_latest_resume_analysis(db=db, user_id=current_user.id, resume_id=resume_id)


@router.post("/{resume_id}/ai-feedback", response_model=ResumeAIFeedbackResponse)
@limiter.limit("10/minute")
async def generate_resume_ai_feedback_endpoint(
    request: Request,
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeAIFeedbackResponse:
    return await generate_and_persist_ai_feedback(
        db=db,
        user_id=current_user.id,
        resume_id=resume_id,
    )
