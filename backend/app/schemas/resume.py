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


class CriterionScoreOut(BaseModel):
    """Deterministic score breakdown for a single rubric criterion."""

    key: Literal[
        "structure",
        "skills",
        "projects",
        "experience",
        "education",
        "certifications",
        "content_quality",
    ]
    label: str
    score: float
    max_score: float
    percentage: float
    status: Literal["strong", "developing", "needs_improvement"]
    matched_signals: list[str]
    missing_signals: list[str]
    explanation: str


class ScoringSuggestionOut(BaseModel):
    """Rule-mapped improvement suggestion with exact recoverable points."""

    rule_id: str
    criterion_key: Literal[
        "structure",
        "skills",
        "projects",
        "experience",
        "education",
        "certifications",
        "content_quality",
    ]
    priority: Literal["high", "medium", "low"]
    potential_gain: float
    message: str


class ExtractedSectionsMetadataOut(BaseModel):
    """Structural resume metadata (never includes raw text or filesystem paths)."""

    detected_sections: list[str]
    missing_sections: list[str]
    word_count: int
    bullet_count: int
    action_verb_count: int
    quantified_metric_count: int
    has_email: bool
    has_phone: bool
    has_technical_links: bool
    technical_link_types: list[str]


class ProjectRewriteOut(BaseModel):
    """Suggested phrasing improvement for an existing project in the resume."""

    project_title: str
    suggested_rewrite: str
    rationale: str


class WordingRecommendationOut(BaseModel):
    """Actionable wording recommendation for a resume section or presentation aspect."""

    area: str
    recommendation: str


class MissingSkillSuggestionOut(BaseModel):
    """Resume-coverage suggestion for a missing skill or baseline category."""

    skill_or_category: str
    reason: str


class ResumeAIFeedbackOut(BaseModel):
    """Persisted AI feedback attached to a scored ResumeAnalysis snapshot."""

    mode: Literal["live", "demo"]
    provider: Literal["gemini", "deterministic_demo"]
    model: str
    notice: str
    professional_summary: str
    improvement_suggestions: list[str]
    project_rewrites: list[ProjectRewriteOut]
    wording_recommendations: list[WordingRecommendationOut]
    missing_skill_suggestions: list[MissingSkillSuggestionOut]
    disclaimer: str
    generated_at: datetime


class ResumeAIFeedbackResponse(ResumeAIFeedbackOut):
    """Response from POST /api/v1/resumes/{resume_id}/ai-feedback."""

    analysis_id: uuid.UUID
    resume_id: uuid.UUID


class ResumeScoreResponse(BaseModel):
    """Explainable deterministic rubric score persisted in ResumeAnalysis."""

    analysis_id: uuid.UUID
    resume_id: uuid.UUID
    overall_score: float
    max_score: float
    score_band: Literal["strong", "developing", "needs_improvement"]
    data_source: str
    rubric_version: str
    disclaimer: str
    coverage_gaps_note: str
    persisted_skill_count: int
    criteria: list[CriterionScoreOut]
    extracted_sections: ExtractedSectionsMetadataOut
    strengths: list[str]
    weaknesses: list[str]
    missing_information: list[str]
    heuristic_coverage_gaps: list[str]
    suggestions: list[ScoringSuggestionOut]
    ai_feedback: ResumeAIFeedbackOut | None = None
    created_at: datetime


class ResumeAnalysisSummaryOut(BaseModel):
    """Lightweight summary entry for analysis history listing."""

    analysis_id: uuid.UUID
    resume_id: uuid.UUID
    overall_score: float
    max_score: float
    score_band: Literal["strong", "developing", "needs_improvement"]
    data_source: str
    rubric_version: str
    persisted_skill_count: int
    ai_feedback_mode: Literal["live", "demo"] | None = None
    created_at: datetime


class ResumeAnalysisListResponse(BaseModel):
    """Response from GET /api/v1/resumes/{resume_id}/analyses."""

    resume_id: uuid.UUID
    items: list[ResumeAnalysisSummaryOut]
    total: int
