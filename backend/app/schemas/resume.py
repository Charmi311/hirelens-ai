import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ResumeOut(BaseModel):
    """Public metadata for an uploaded resume (excludes internal paths and raw text)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_filename: str
    mime_type: str
    file_size_bytes: int
    content_hash: str | None
    uploaded_at: datetime


class ResumeListResponse(BaseModel):
    items: list[ResumeOut]
    total: int


class ResumeDeleteResponse(BaseModel):
    id: uuid.UUID
    message: str


class ResumeExtractionResponse(BaseModel):
    """Extraction outcome metadata (never exposes internal storage paths or full text)."""

    resume_id: uuid.UUID
    extraction_status: Literal["extracted", "ocr_required", "empty"]
    extracted_char_count: int
    extracted_at: datetime | None = None
    message: str


class ExtractedSkillOut(BaseModel):
    """Normalized skill extracted from a resume with heuristic confidence metadata."""

    skill_id: int
    name: str
    normalized_name: str
    category: str
    confidence_score: float
    match_method: str
    matched_terms: list[str]
    explanation: str
    extracted_at: datetime


class ResumeSkillExtractionResponse(BaseModel):
    """Response from POST /api/v1/resumes/{resume_id}/extract-skills."""

    resume_id: uuid.UUID
    total_skills: int
    categories_summary: dict[str, int]
    skills: list[ExtractedSkillOut]
    extracted_at: datetime


class ResumeSkillListResponse(BaseModel):
    """Response from GET /api/v1/resumes/{resume_id}/skills."""

    resume_id: uuid.UUID
    total_skills: int
    categories_summary: dict[str, int]
    skills: list[ExtractedSkillOut]
