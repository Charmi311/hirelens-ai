import uuid
from collections import Counter
from datetime import UTC, datetime

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError
from app.ml.skill_extractor import ExtractedSkillResult, get_skill_extractor
from app.models.job import Skill, UserSkill
from app.models.resume import Resume, ResumeSkill
from app.schemas.resume import (
    ExtractedSkillOut,
    ResumeSkillExtractionResponse,
    ResumeSkillListResponse,
)


async def _get_owned_resume(db: AsyncSession, user_id: uuid.UUID, resume_id: uuid.UUID) -> Resume:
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


async def _upsert_canonical_skills(
    db: AsyncSession,
    extracted: list[ExtractedSkillResult],
) -> dict[str, Skill]:
    """Fetch or safely insert canonical Skill records keyed by normalized_name."""
    if not extracted:
        return {}

    norms = [item.normalized_name for item in extracted]
    existing_rows = await db.scalars(select(Skill).where(Skill.normalized_name.in_(norms)))
    skill_by_norm: dict[str, Skill] = {row.normalized_name: row for row in existing_rows.all()}

    for item in extracted:
        if item.normalized_name in skill_by_norm:
            continue
        try:
            async with db.begin_nested():
                new_skill = Skill(
                    name=item.name,
                    normalized_name=item.normalized_name,
                    category=item.category,
                )
                db.add(new_skill)
                await db.flush()
            skill_by_norm[item.normalized_name] = new_skill
        except IntegrityError:
            # Handle concurrent insert of the same canonical skill safely.
            existing = await db.scalar(
                select(Skill).where(Skill.normalized_name == item.normalized_name)
            )
            if existing is None:
                raise
            skill_by_norm[item.normalized_name] = existing

    return skill_by_norm


async def reconcile_user_skills_from_resumes(db: AsyncSession, user_id: uuid.UUID) -> None:
    """Safely sync user_skills from remaining resume_skills without altering manual skills."""
    support_stmt = (
        select(ResumeSkill.skill_id, func.max(ResumeSkill.confidence_score))
        .join(Resume, Resume.id == ResumeSkill.resume_id)
        .where(Resume.user_id == user_id)
        .group_by(ResumeSkill.skill_id)
    )
    supported_rows = (await db.execute(support_stmt)).all()
    supported_map: dict[int, float] = {int(row[0]): float(row[1]) for row in supported_rows}

    existing_user_skills = (
        await db.scalars(select(UserSkill).where(UserSkill.user_id == user_id))
    ).all()
    existing_by_skill = {row.skill_id: row for row in existing_user_skills}
    now = datetime.now(UTC)

    for skill_id, max_conf in supported_map.items():
        current = existing_by_skill.get(skill_id)
        if current is None:
            db.add(
                UserSkill(
                    user_id=user_id,
                    skill_id=skill_id,
                    proficiency_level="mentioned",
                    source="resume_nlp",
                    confidence_score=max_conf,
                    updated_at=now,
                )
            )
        elif current.source == "resume_nlp":
            current.confidence_score = max_conf
            current.updated_at = now
        # Manually added skills (source != "resume_nlp") are preserved untouched.

    for current in existing_user_skills:
        if current.source == "resume_nlp" and current.skill_id not in supported_map:
            await db.delete(current)


def _to_skill_out(row: ResumeSkill) -> ExtractedSkillOut:
    return ExtractedSkillOut(
        skill_id=row.skill_id,
        name=row.skill.name,
        normalized_name=row.skill.normalized_name,
        category=row.skill.category,
        confidence_score=row.confidence_score,
        match_method=row.match_method,
        matched_terms=list(row.matched_terms),
        explanation=row.explanation,
        extracted_at=row.extracted_at,
    )


async def _fetch_resume_skill_rows(db: AsyncSession, resume_id: uuid.UUID) -> list[ResumeSkill]:
    stmt = (
        select(ResumeSkill)
        .options(selectinload(ResumeSkill.skill))
        .where(ResumeSkill.resume_id == resume_id)
    )
    rows = list((await db.scalars(stmt)).all())
    rows.sort(key=lambda r: (-r.confidence_score, r.skill.category, r.skill.name))
    return rows


async def extract_and_persist_resume_skills(
    db: AsyncSession,
    user_id: uuid.UUID,
    resume_id: uuid.UUID,
) -> ResumeSkillExtractionResponse:
    """Extract normalized skills from resume text, reconcile resume_skills, and sync user_skills."""
    resume = await _get_owned_resume(db, user_id, resume_id)
    if not resume.extracted_text or not resume.extracted_text.strip():
        raise AppError(
            message="Resume text has not been extracted yet. Run text extraction first.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="resume_text_not_extracted",
        )

    extractor = get_skill_extractor()
    extracted = extractor.extract(resume.extracted_text)
    now = datetime.now(UTC)

    try:
        skill_by_norm = await _upsert_canonical_skills(db, extracted)
        existing_rs = (
            await db.scalars(select(ResumeSkill).where(ResumeSkill.resume_id == resume.id))
        ).all()
        existing_by_skill_id = {row.skill_id: row for row in existing_rs}
        new_skill_ids: set[int] = set()

        for item in extracted:
            canonical = skill_by_norm[item.normalized_name]
            new_skill_ids.add(canonical.id)
            current = existing_by_skill_id.get(canonical.id)
            if current is None:
                db.add(
                    ResumeSkill(
                        resume_id=resume.id,
                        skill_id=canonical.id,
                        confidence_score=item.confidence_score,
                        match_method=item.match_method,
                        matched_terms=list(item.matched_terms),
                        explanation=item.explanation,
                        extracted_at=now,
                    )
                )
            else:
                current.confidence_score = item.confidence_score
                current.match_method = item.match_method
                current.matched_terms = list(item.matched_terms)
                current.explanation = item.explanation
                current.extracted_at = now

        for stale in existing_rs:
            if stale.skill_id not in new_skill_ids:
                await db.delete(stale)

        await db.flush()
        await reconcile_user_skills_from_resumes(db, user_id)
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    persisted_rows = await _fetch_resume_skill_rows(db, resume.id)
    skills_out = [_to_skill_out(row) for row in persisted_rows]
    categories_summary = dict(sorted(Counter(s.category for s in skills_out).items()))

    return ResumeSkillExtractionResponse(
        resume_id=resume.id,
        total_skills=len(skills_out),
        categories_summary=categories_summary,
        skills=skills_out,
        extracted_at=now,
    )


async def get_resume_skills(
    db: AsyncSession,
    user_id: uuid.UUID,
    resume_id: uuid.UUID,
) -> ResumeSkillListResponse:
    """Return persisted extracted skills for an owner-verified resume."""
    resume = await _get_owned_resume(db, user_id, resume_id)
    persisted_rows = await _fetch_resume_skill_rows(db, resume.id)
    skills_out = [_to_skill_out(row) for row in persisted_rows]
    categories_summary = dict(sorted(Counter(s.category for s in skills_out).items()))

    return ResumeSkillListResponse(
        resume_id=resume.id,
        total_skills=len(skills_out),
        categories_summary=categories_summary,
        skills=skills_out,
    )
