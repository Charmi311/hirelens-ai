import uuid
from datetime import datetime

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
