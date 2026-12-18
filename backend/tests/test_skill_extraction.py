import json
import uuid
from pathlib import Path

import pymupdf
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.ml.skill_extractor import (
    SkillExtractor,
    get_skill_extractor,
    load_and_validate_taxonomy,
)
from app.models.job import Skill, UserSkill
from app.models.resume import Resume, ResumeSkill
from app.models.user import User

PDF_MIME = "application/pdf"


def make_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture(autouse=True)
def isolated_upload_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()
    limiter._storage.reset()
    yield tmp_path
    get_settings.cache_clear()


async def register_user(client: AsyncClient, email: str) -> tuple[dict[str, str], uuid.UUID]:
    res = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!", "full_name": "Skill Tester"},
    )
    assert res.status_code == 201
    body = res.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, uuid.UUID(body["user"]["id"])


def test_taxonomy_validation_detects_duplicates_and_collisions(tmp_path: Path) -> None:
    entries = load_and_validate_taxonomy()
    assert len(entries) >= 70
    assert len({e.category for e in entries}) == 10

    dup_file = tmp_path / "dup.json"
    dup_file.write_text(
        json.dumps([
            {"name": "Python", "normalized_name": "python", "category": "Programming Languages"},
            {"name": "Python", "normalized_name": "py2", "category": "Programming Languages"},
        ]),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Duplicate canonical skill name"):
        load_and_validate_taxonomy(dup_file)

    col_file = tmp_path / "collision.json"
    col_file.write_text(
        json.dumps([
            {
                "name": "JavaScript",
                "normalized_name": "javascript",
                "category": "Programming Languages",
                "aliases": ["js"],
            },
            {
                "name": "CustomJS",
                "normalized_name": "customjs",
                "category": "Frontend",
                "aliases": ["js"],
            },
        ]),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Alias collision"):
        load_and_validate_taxonomy(col_file)


def test_nlp_extractor_normalization_aliases_dedup_and_false_positives() -> None:
    extractor: SkillExtractor = get_skill_extractor()

    # False-positive traps: none of Java, C, Go, R, SQL, PostgreSQL, CSS, GitHub, HF should trigger
    trap_text = (
        "Summary\n"
        "Completed PG Diploma at C-DAC under John C. Smith and R. Sharma.\n"
        "Worked on R&D projects at Google to go to market and go live with React, "
        "MongoDB, MySQL, SQLite, Tailwind CSS, GitHub Actions, Sentence Transformers, "
        "Next JS, Node.js, and CI/CD.\n"
        "Used JavaScript and TypeScript."
    )
    trap_results = {r.normalized_name: r for r in extractor.extract(trap_text)}

    for forbidden in (
        "java",
        "c",
        "go",
        "r",
        "sql",
        "postgresql",
        "css",
        "github",
        "huggingface_transformers",
    ):
        assert forbidden not in trap_results, f"False positive triggered for '{forbidden}'"

    assert "javascript" in trap_results
    assert "typescript" in trap_results
    assert "tailwindcss" in trap_results
    assert "github_actions" in trap_results
    assert "sentence_transformers" in trap_results
    assert "nextjs" in trap_results
    assert "nodejs" in trap_results

    # Positive aliases, deduplication, and strict short tokens
    rich_text = (
        "Technical Skills:\n"
        "Python, Python 3, Postgres, psql, sklearn, k8s, C, Go, R, SQL\n\n"
        "Projects:\n"
        "Built RESTful APIs using FastAPI and Python 3."
    )
    rich_results = {r.normalized_name: r for r in extractor.extract(rich_text)}
    assert rich_results["python"].confidence_score == 0.95
    assert len(rich_results["python"].matched_terms) >= 2
    assert rich_results["postgresql"].name == "PostgreSQL"
    assert set(t.lower() for t in rich_results["postgresql"].matched_terms) == {"postgres", "psql"}
    assert rich_results["scikit_learn"].name == "Scikit-learn"
    assert rich_results["kubernetes"].name == "Kubernetes"
    assert rich_results["c"].name == "C"
    assert rich_results["go"].name == "Go"
    assert rich_results["r"].name == "R"
    assert rich_results["sql"].name == "SQL"
    assert rich_results["fastapi"].confidence_score == 0.85
    assert rich_results["rest_api"].name == "REST API"
    for r in rich_results.values():
        assert 0.0 <= r.confidence_score <= 1.0


@pytest.mark.asyncio
async def test_extract_skills_requires_extracted_text_and_enforces_ownership(
    client: AsyncClient,
) -> None:
    assert (await client.post(f"/api/v1/resumes/{uuid.uuid4()}/extract-skills")).status_code == 401

    user_a, _ = await register_user(client, "skilla@dau.ac.in")
    user_b, _ = await register_user(client, "skillb@dau.ac.in")

    up = await client.post(
        "/api/v1/resumes/upload",
        headers=user_a,
        files={"file": ("cv.pdf", make_pdf("Python FastAPI Docker"), PDF_MIME)},
    )
    assert up.status_code == 201
    resume_id = up.json()["id"]

    # Before /extract -> 400 resume_text_not_extracted
    before = await client.post(f"/api/v1/resumes/{resume_id}/extract-skills", headers=user_a)
    assert before.status_code == 400
    assert before.json()["code"] == "resume_text_not_extracted"

    # Cross-user access -> 404
    assert (
        await client.post(f"/api/v1/resumes/{resume_id}/extract-skills", headers=user_b)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/resumes/{resume_id}/skills", headers=user_b)
    ).status_code == 404


@pytest.mark.asyncio
async def test_multi_resume_reconciliation_manual_preservation_and_idempotency(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    headers, user_id = await register_user(client, "sync@dau.ac.in")

    # Seed manual user skill ("Python", proficiency="advanced", source="manual")
    python_skill = Skill(name="Python", normalized_name="python", category="Programming Languages")
    rust_skill = Skill(name="Rust", normalized_name="rust", category="Programming Languages")
    db_session.add_all([python_skill, rust_skill])
    await db_session.flush()

    db_session.add_all([
        UserSkill(
            user_id=user_id,
            skill_id=python_skill.id,
            proficiency_level="advanced",
            source="manual",
            confidence_score=1.0,
        ),
        UserSkill(
            user_id=user_id,
            skill_id=rust_skill.id,
            proficiency_level="intermediate",
            source="manual",
            confidence_score=1.0,
        ),
    ])
    await db_session.commit()

    # Upload & extract Resume 1 (Python, Docker)
    up1 = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("r1.pdf", make_pdf("Technical Skills:\nPython, Docker"), PDF_MIME)},
    )
    r1_id = up1.json()["id"]
    ext1 = await client.post(f"/api/v1/resumes/{r1_id}/extract", headers=headers)
    assert ext1.status_code == 200
    ex1 = await client.post(f"/api/v1/resumes/{r1_id}/extract-skills", headers=headers)
    assert ex1.status_code == 200
    body1 = ex1.json()
    assert body1["total_skills"] == 2
    assert "storage_path" not in body1
    assert "extracted_text" not in body1

    # Idempotent re-extraction on Resume 1 produces exact same count
    ex1_again = await client.post(f"/api/v1/resumes/{r1_id}/extract-skills", headers=headers)
    assert ex1_again.status_code == 200
    assert ex1_again.json()["total_skills"] == 2

    # GET skills returns persisted records
    get1 = await client.get(f"/api/v1/resumes/{r1_id}/skills", headers=headers)
    assert get1.status_code == 200
    assert get1.json()["total_skills"] == 2

    # Upload & extract Resume 2 (Docker, FastAPI)
    up2 = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("r2.pdf", make_pdf("Technical Skills:\nDocker, FastAPI"), PDF_MIME)},
    )
    r2_id = up2.json()["id"]
    ext2 = await client.post(f"/api/v1/resumes/{r2_id}/extract", headers=headers)
    assert ext2.status_code == 200
    ex2 = await client.post(f"/api/v1/resumes/{r2_id}/extract-skills", headers=headers)
    assert ex2.status_code == 200

    # Verify manual "Python" was NOT overwritten
    py_user_skill = await db_session.scalar(
        select(UserSkill).where(UserSkill.user_id == user_id, UserSkill.skill_id == python_skill.id)
    )
    assert py_user_skill is not None
    assert py_user_skill.source == "manual"
    assert py_user_skill.proficiency_level == "advanced"
    assert py_user_skill.confidence_score == 1.0

    # Re-extract Resume 2 with changed text (remove FastAPI, keep Docker)
    r2_row = await db_session.scalar(select(Resume).where(Resume.id == uuid.UUID(r2_id)))
    assert r2_row is not None
    r2_row.extracted_text = "Technical Skills:\nDocker"
    await db_session.commit()

    ex2_updated = await client.post(f"/api/v1/resumes/{r2_id}/extract-skills", headers=headers)
    assert ex2_updated.status_code == 200
    assert ex2_updated.json()["total_skills"] == 1

    user_skills_after_reextract = (
        await db_session.scalars(select(UserSkill).where(UserSkill.user_id == user_id))
    ).all()
    skill_ids = {us.skill_id for us in user_skills_after_reextract}
    fastapi_skill = await db_session.scalar(select(Skill).where(Skill.normalized_name == "fastapi"))
    docker_skill = await db_session.scalar(select(Skill).where(Skill.normalized_name == "docker"))
    assert fastapi_skill is not None and docker_skill is not None
    assert fastapi_skill.id not in skill_ids
    assert docker_skill.id in skill_ids

    # Delete Resume 1 -> Docker is STILL supported by Resume 2, so Docker stays in user_skills
    assert (await client.delete(f"/api/v1/resumes/{r1_id}", headers=headers)).status_code == 200
    docker_still = await db_session.scalar(
        select(UserSkill).where(UserSkill.user_id == user_id, UserSkill.skill_id == docker_skill.id)
    )
    assert docker_still is not None

    # Delete Resume 2 (last resume supporting Docker) -> manual skills preserved
    assert (await client.delete(f"/api/v1/resumes/{r2_id}", headers=headers)).status_code == 200
    remaining = (
        await db_session.scalars(select(UserSkill).where(UserSkill.user_id == user_id))
    ).all()
    assert {u.skill_id for u in remaining} == {python_skill.id, rust_skill.id}
    assert all(u.source == "manual" for u in remaining)


@pytest.mark.asyncio
async def test_skill_extraction_transaction_rollback_on_commit_failure(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers, user_id = await register_user(client, "rollback_skills@dau.ac.in")
    up = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("rb.pdf", make_pdf("Technical Skills:\nPython, PyTorch"), PDF_MIME)},
    )
    resume_id = up.json()["id"]
    ext_rb = await client.post(f"/api/v1/resumes/{resume_id}/extract", headers=headers)
    assert ext_rb.status_code == 200

    async def fail_commit() -> None:
        raise RuntimeError("Simulated skill persistence failure")

    monkeypatch.setattr(db_session, "commit", fail_commit)
    with pytest.raises(RuntimeError, match="Simulated skill persistence failure"):
        await client.post(f"/api/v1/resumes/{resume_id}/extract-skills", headers=headers)
    monkeypatch.undo()

    rs_rows = (
        await db_session.scalars(
            select(ResumeSkill).where(ResumeSkill.resume_id == uuid.UUID(resume_id))
        )
    ).all()
    us_rows = (
        await db_session.scalars(select(UserSkill).where(UserSkill.user_id == user_id))
    ).all()
    assert rs_rows == []
    assert us_rows == []
    assert await db_session.scalar(select(User).where(User.id == user_id)) is not None
