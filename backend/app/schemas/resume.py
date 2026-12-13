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
