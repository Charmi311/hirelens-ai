import json
import uuid
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.ml.section_parser import parse_resume_sections
from app.models.resume import Resume, ResumeAnalysis
from app.services.scoring_service import (
    CRITERION_LABELS,
    CRITERION_WEIGHTS,
    compute_deterministic_resume_score,
    determine_score_band,
)

PDF_MIME = "application/pdf"

RICH_RESUME_TEXT = (
    "Aarav Mehta\n"
    "aarav.mehta@example.com | +91 98765 43210 | "
    "github.com/aaravmehta | linkedin.com/in/aaravmehta\n\n"
    "Professional Summary\n"
    "MScIT student building full-stack APIs and applied machine learning workflows "
    "with measurable reliability and performance outcomes.\n\n"
    "Technical Skills\n"
    "Python, TypeScript, Java, SQL, FastAPI, Angular, PostgreSQL, Redis, Docker, Git, "
    "Scikit-learn, PyTorch, Linux, Data Structures\n\n"
    "Projects\n"
    "1. HireLens AI \u2014 Placement Platform | FastAPI, Angular, PostgreSQL, Docker\n"
    "- Architected REST API endpoints and JWT auth, "
    "reducing cold API latency by 38% (from 260ms to 160ms).\n"
    "- Automated PostgreSQL schema migrations and 45+ integration tests "
    "supporting 1,200+ sample queries.\n"
    "2. Semantic Resume Ranker | Python, Scikit-learn, PyTorch\n"
    "- Engineered vector similarity pipeline improving baseline retrieval precision "
    "by 18% on 500+ test pairs.\n"
    "- Deployed containerized inference API with health checks and structured validation.\n"
    "3. Cloud Log Aggregator | Java, Redis, Docker\n"
    "- Built multi-threaded ingestion service processing 2,500+ records per minute "
    "with 99.5% uptime.\n\n"
    "Work Experience\n"
    "Software Engineering Intern \u2014 FinStack Labs (May 2025 - Jul 2025)\n"
    "- Implemented asynchronous FastAPI microservices and PostgreSQL indexing, "
    "cutting P95 query latency by 42%.\n"
    "- Collaborated with 4 engineers to deliver unit-tested REST endpoints "
    "deployed in Docker containers.\n"
    "Backend Trainee \u2014 CloudBridge Systems (Dec 2024 - Feb 2025)\n"
    "- Developed automated validation scripts and refactored data ingestion pipelines, "
    "saving 12 hours weekly.\n\n"
    "Education\n"
    "Dhirubhai Ambani University (DAU)\n"
    "MScIT \u2014 Information Technology (2024 - 2026)\n"
    "CGPA: 8.85 / 10\n\n"
    "Certifications & Achievements\n"
    "- AWS Certified Cloud Practitioner\n"
    "- 2nd Place \u2014 University Hackathon (Built real-time accessibility API)\n"
)


def make_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 48
    for line in text.strip().splitlines():
        page.insert_text((48, y), line, fontsize=9)
        y += 12
        if y > 780:
            page = doc.new_page()
            y = 48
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
        json={"email": email, "password": "StrongPassword123!", "full_name": "Scoring Tester"},
    )
    assert res.status_code == 201
    body = res.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, uuid.UUID(body["user"]["id"])


async def upload_extract_and_optional_skills(
    client: AsyncClient,
    headers: dict[str, str],
    text: str,
    *,
    filename: str = "resume.pdf",
    run_skills: bool = True,
) -> str:
    pdf_bytes = make_pdf(text)
    upload = await client.post(
        "/api/v1/resumes/upload",
        files={"file": (filename, pdf_bytes, PDF_MIME)},
        headers=headers,
    )
    assert upload.status_code == 201
    resume_id = upload.json()["id"]

    extract = await client.post(f"/api/v1/resumes/{resume_id}/extract", headers=headers)
    assert extract.status_code == 200
    assert extract.json()["extraction_status"] == "extracted"

    if run_skills:
        skills_res = await client.post(
            f"/api/v1/resumes/{resume_id}/extract-skills",
            headers=headers,
        )
        assert skills_res.status_code == 200
    return resume_id


def test_rubric_weights_sum_to_100_and_labels_are_accurate() -> None:
    assert sum(CRITERION_WEIGHTS.values()) == 100.0
    assert CRITERION_LABELS["skills"] == "Technical Skills Breadth and Stack Coverage"
    assert "Depth" not in CRITERION_LABELS["skills"]


def test_score_band_and_criterion_boundaries() -> None:
    assert determine_score_band(0.0) == "needs_improvement"
    assert determine_score_band(49.99) == "needs_improvement"
    assert determine_score_band(50.0) == "developing"
    assert determine_score_band(74.99) == "developing"
    assert determine_score_band(75.0) == "strong"
    assert determine_score_band(100.0) == "strong"


def test_section_parser_rejects_dates_phones_versions_and_exam_grades_as_metrics() -> None:
    misleading_text = """
Rahul Patel
rahul.patel@example.com | +91 98765 43210 | 05/08/2024

Education
B.Tech Computer Science (2021 - 2025)
12th Board: 94.2% | 10th SSC: 91% | CGPA: 8.9/10

Projects
Student Portal v2.4.1
- Built with Python 3.12 and PostgreSQL 18 on port 8000 during 01/2025 - 04/2025.
"""
    parsed = parse_resume_sections(misleading_text)
    assert parsed.has_email is True
    assert parsed.has_phone is True
    assert parsed.has_technical_links is False
    assert parsed.quantified_metric_count == 0
    assert parsed.education_has_degree_or_institution is True
    assert parsed.education_has_dates is True
    assert parsed.education_has_academic_score is True

    valid_metrics_text = """
Projects
Telemetry Service
- Reduced p95 latency by 35% (320ms to 208ms) across 1,500+ users with 2.5x throughput.
"""
    parsed_valid = parse_resume_sections(valid_metrics_text)
    assert parsed_valid.quantified_metric_count >= 3


def test_skill_tier_scaling_and_multiple_categories() -> None:
    def fake_skill(name: str, category: str):
        return SimpleNamespace(
            skill=SimpleNamespace(name=name, normalized_name=name.lower(), category=category),
            matched_terms=[name],
        )

    base_text = "Summary\nBuilt backend web applications."
    zero_out = compute_deterministic_resume_score(base_text, [])
    assert next(c for c in zero_out.criteria if c.key == "skills").score == 0.0

    three_one_cat = [
        fake_skill("Python", "Programming Languages"),
        fake_skill("Java", "Programming Languages"),
        fake_skill("C++", "Programming Languages"),
    ]
    out_3 = compute_deterministic_resume_score(base_text, three_one_cat)
    # 3 skills -> 4.0 pts + 1 category -> 2.0 pts + no applied stack pairing -> 0.0 = 6.0
    assert next(c for c in out_3.criteria if c.key == "skills").score == 6.0

    nine_four_cats = [
        fake_skill("Python", "Programming Languages"),
        fake_skill("TypeScript", "Programming Languages"),
        fake_skill("FastAPI", "Backend"),
        fake_skill("Django", "Backend"),
        fake_skill("PostgreSQL", "Databases"),
        fake_skill("Redis", "Databases"),
        fake_skill("Docker", "Cloud and DevOps"),
        fake_skill("Git", "Developer Tools"),
        fake_skill("PyTorch", "AI and Machine Learning"),
    ]
    out_9 = compute_deterministic_resume_score(base_text, nine_four_cats)
    # 9 skills -> 12.0 + 4+ cats -> 8.0 + pairing -> 2.0 = 22.0
    assert next(c for c in out_9.criteria if c.key == "skills").score == 22.0


def test_no_technical_links_penalty() -> None:
    no_links_text = """
Student Name
student@example.com | +91 91234 56789

Education
MScIT at Dhirubhai Ambani University (2024 - 2026)
"""
    out = compute_deterministic_resume_score(no_links_text, [])
    structure = next(c for c in out.criteria if c.key == "structure")
    assert out.extracted_sections.has_technical_links is False
    assert any(
        s.rule_id == "structure_missing_technical_links" and s.potential_gain == 2.0
        for s in out.suggestions
    )
    # email (3) + phone (2) + 1/4 core section (1.5) + 0 link + 0 words (<150) = 6.5
    assert structure.score == 6.5


def test_inline_project_sublabels_do_not_hijack_section_detection() -> None:
    resume_text = (
        "Projects\n"
        "1. HireLens AI\n"
        "Tech Stack: Python, FastAPI, PostgreSQL\n"
        "- Architected REST endpoints reducing latency by 30%.\n"
        "2. Vector Ranker\n"
        "Technologies: PyTorch, Docker\n"
        "- Deployed inference API serving 400+ queries.\n"
        "Skills: PyTorch\n"
        "- Automated evaluation scripts.\n\n"
        "Technical Skills: Python, FastAPI, PostgreSQL, PyTorch, Docker\n"
        "Education\n"
        "MScIT, DAU (2024 - 2026)\n"
        "Certifications: AWS Cloud Practitioner\n"
    )
    parsed = parse_resume_sections(resume_text)
    assert parsed.project_entry_count == 2
    proj_body = "\n".join(parsed.sections["projects"])
    assert "Tech Stack: Python, FastAPI, PostgreSQL" in proj_body
    assert "Technologies: PyTorch, Docker" in proj_body
    assert "Architected REST endpoints" in proj_body
    assert "Deployed inference API" in proj_body
    assert "skills" in parsed.detected_sections
    assert "education" in parsed.detected_sections
    assert "certifications" in parsed.detected_sections
    assert "Python, FastAPI, PostgreSQL, PyTorch, Docker" in "\n".join(parsed.sections["skills"])


def test_sectioned_resume_excludes_skills_and_education_from_action_verb_fallback() -> None:
    sectioned_only = (
        "Jane Doe\n"
        "Built next-gen tools enthusiast | jane@example.com\n\n"
        "Education\n"
        "B.Tech Computer Science, University of Delhi (2021 - 2025)\n\n"
        "Technical Skills\n"
        "Automated Testing, Tested Pipelines, Developed Curriculum, Designed Systems\n"
    )
    parsed_sectioned = parse_resume_sections(sectioned_only)
    assert set(parsed_sectioned.detected_sections) == {"education", "skills"}
    assert parsed_sectioned.action_verb_count == 0
    assert parsed_sectioned.action_verbs == ()

    # Unsectioned text (no headings) still scans raw content for action verbs.
    unsectioned = "Built REST APIs and deployed Docker containers for 500+ users."
    parsed_unsectioned = parse_resume_sections(unsectioned)
    assert parsed_unsectioned.detected_sections == ()
    assert parsed_unsectioned.action_verb_count >= 2


def test_experience_prose_sentences_do_not_inflate_role_count() -> None:
    dated_with_prose = (
        "Experience\n"
        "Software Engineering Intern | FinStack Labs (May 2025 - Jul 2025)\n"
        "Worked closely with backend engineers on deployment.\n"
        "Collaborated with senior developers on database optimization\n"
        "- Implemented FastAPI endpoints reducing latency by 25%.\n"
    )
    parsed_dated = parse_resume_sections(dated_with_prose)
    assert parsed_dated.experience_entry_count == 1

    undated_with_prose = (
        "Experience\n"
        "Software Engineering Intern | FinStack Labs\n"
        "Worked closely with backend engineers on deployment\n"
        "- Built unit tests and improved query speed by 20%.\n"
    )
    parsed_undated = parse_resume_sections(undated_with_prose)
    assert parsed_undated.experience_entry_count == 1


@pytest.mark.asyncio
async def test_rich_resume_full_pipeline_scoring_and_privacy(client: AsyncClient) -> None:
    headers, _ = await register_user(client, "rich_scorer@example.com")
    resume_id = await upload_extract_and_optional_skills(client, headers, RICH_RESUME_TEXT)

    res = await client.post(f"/api/v1/resumes/{resume_id}/score", headers=headers)
    assert res.status_code == 200
    body = res.json()

    assert body["data_source"] == "rule_based"
    assert body["max_score"] == 100.0
    assert body["overall_score"] >= 80.0
    assert body["score_band"] == "strong"
    assert body["persisted_skill_count"] >= 10
    assert len(body["criteria"]) == 7
    assert sum(c["max_score"] for c in body["criteria"]) == 100.0
    for c in body["criteria"]:
        assert 0.0 <= c["score"] <= c["max_score"]

    skills_crit = next(c for c in body["criteria"] if c["key"] == "skills")
    assert skills_crit["label"] == "Technical Skills Breadth and Stack Coverage"

    serialized = json.dumps(body).lower()
    assert "extracted_text" not in serialized
    assert "storage_path" not in serialized
    assert "verified skills" not in serialized
    assert "heuristic" in body["coverage_gaps_note"].lower()
    assert "not a hiring probability" in body["disclaimer"].lower()


@pytest.mark.asyncio
async def test_sparse_resume_missing_sections_and_fair_experience_copy(client: AsyncClient) -> None:
    headers, _ = await register_user(client, "sparse_scorer@example.com")
    sparse_text = """
Ananya Shah
ananya@example.com

Education
B.Sc. Computer Science, Gujarat University
"""
    resume_id = await upload_extract_and_optional_skills(
        client, headers, sparse_text, run_skills=False
    )

    res = await client.post(f"/api/v1/resumes/{resume_id}/score", headers=headers)
    assert res.status_code == 200
    body = res.json()

    assert body["score_band"] == "needs_improvement"
    assert body["overall_score"] < 50.0
    assert body["persisted_skill_count"] == 0

    by_key = {c["key"]: c for c in body["criteria"]}
    assert by_key["skills"]["score"] == 0.0
    assert by_key["projects"]["score"] == 0.0
    assert by_key["experience"]["score"] == 0.0
    assert by_key["certifications"]["score"] == 0.0
    assert by_key["education"]["score"] == 6.0  # section (3) + degree/institution (3), no dates/GPA

    # Verify fairness copy for missing experience.
    exp_suggestion = next(
        s for s in body["suggestions"] if s["criterion_key"] == "experience"
    )
    assert exp_suggestion["potential_gain"] == 15.0
    assert "does not indicate a lack of ability" in exp_suggestion["message"]
    assert "projects" in exp_suggestion["message"].lower()
    assert "lacks ability" not in json.dumps(body).lower()

    # Check rule-mapped priorities & missing_information vs heuristic coverage gaps.
    assert "Work experience or internship section" in body["missing_information"]
    assert "Projects section" in body["missing_information"]
    assert "Certifications or Achievements section" in body["missing_information"]
    assert len(body["heuristic_coverage_gaps"]) == 5
    for suggestion in body["suggestions"]:
        assert suggestion["rule_id"]
        assert suggestion["potential_gain"] > 0
        if suggestion["potential_gain"] >= 5.0:
            assert suggestion["priority"] == "high"
        elif suggestion["potential_gain"] >= 2.0:
            assert suggestion["priority"] == "medium"
        else:
            assert suggestion["priority"] == "low"


@pytest.mark.asyncio
async def test_scoring_requires_extracted_text(client: AsyncClient) -> None:
    headers, _ = await register_user(client, "no_extract@example.com")
    upload = await client.post(
        "/api/v1/resumes/upload",
        files={"file": ("raw.pdf", make_pdf(RICH_RESUME_TEXT), PDF_MIME)},
        headers=headers,
    )
    assert upload.status_code == 201
    resume_id = upload.json()["id"]

    res = await client.post(f"/api/v1/resumes/{resume_id}/score", headers=headers)
    assert res.status_code == 400
    assert res.json()["code"] == "resume_text_not_extracted"


@pytest.mark.asyncio
async def test_scoring_is_deterministic_and_preserves_history_newest_first(
    client: AsyncClient,
) -> None:
    headers, _ = await register_user(client, "history_tester@example.com")
    resume_id = await upload_extract_and_optional_skills(client, headers, RICH_RESUME_TEXT)

    # Latest endpoint must 404 before any scoring run.
    before = await client.get(f"/api/v1/resumes/{resume_id}/analyses/latest", headers=headers)
    assert before.status_code == 404
    assert before.json()["code"] == "analysis_not_found"

    first = await client.post(f"/api/v1/resumes/{resume_id}/score", headers=headers)
    second = await client.post(f"/api/v1/resumes/{resume_id}/score", headers=headers)
    assert first.status_code == 200
    assert second.status_code == 200

    b1 = first.json()
    b2 = second.json()
    assert b1["analysis_id"] != b2["analysis_id"]
    assert b1["overall_score"] == b2["overall_score"]
    assert b1["criteria"] == b2["criteria"]

    latest = await client.get(f"/api/v1/resumes/{resume_id}/analyses/latest", headers=headers)
    assert latest.status_code == 200
    assert latest.json()["analysis_id"] == b2["analysis_id"]

    history = await client.get(f"/api/v1/resumes/{resume_id}/analyses", headers=headers)
    assert history.status_code == 200
    hist_body = history.json()
    assert hist_body["total"] == 2
    assert [item["analysis_id"] for item in hist_body["items"]] == [
        b2["analysis_id"],
        b1["analysis_id"],
    ]


@pytest.mark.asyncio
async def test_scoring_auth_ownership_and_missing_resume(client: AsyncClient) -> None:
    headers_a, _ = await register_user(client, "owner_score@example.com")
    headers_b, _ = await register_user(client, "other_score@example.com")
    resume_id = await upload_extract_and_optional_skills(client, headers_a, RICH_RESUME_TEXT)
    await client.post(f"/api/v1/resumes/{resume_id}/score", headers=headers_a)

    # Unauthenticated checks
    assert (await client.post(f"/api/v1/resumes/{resume_id}/score")).status_code == 401
    assert (await client.get(f"/api/v1/resumes/{resume_id}/analyses")).status_code == 401
    assert (await client.get(f"/api/v1/resumes/{resume_id}/analyses/latest")).status_code == 401

    # Cross-user checks
    assert (
        await client.post(f"/api/v1/resumes/{resume_id}/score", headers=headers_b)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/resumes/{resume_id}/analyses", headers=headers_b)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/resumes/{resume_id}/analyses/latest", headers=headers_b)
    ).status_code == 404

    # Non-existent resume UUID
    missing_id = str(uuid.uuid4())
    assert (
        await client.post(f"/api/v1/resumes/{missing_id}/score", headers=headers_a)
    ).status_code == 404


@pytest.mark.asyncio
async def test_scoring_db_failure_rolls_back_cleanly(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers, _ = await register_user(client, "rollback_score@example.com")
    resume_id = await upload_extract_and_optional_skills(client, headers, RICH_RESUME_TEXT)

    async def broken_commit(*args, **kwargs):
        raise RuntimeError("Simulated commit failure")

    monkeypatch.setattr(AsyncSession, "commit", broken_commit)

    with pytest.raises(RuntimeError, match="Simulated commit failure"):
        await client.post(f"/api/v1/resumes/{resume_id}/score", headers=headers)

    monkeypatch.undo()
    await db_session.rollback()
    persisted = (
        await db_session.scalars(
            select(ResumeAnalysis).where(ResumeAnalysis.resume_id == uuid.UUID(resume_id))
        )
    ).all()
    assert persisted == []

    # Resume metadata and extracted_text remain intact.
    resume = await db_session.scalar(select(Resume).where(Resume.id == uuid.UUID(resume_id)))
    assert resume is not None
    assert resume.extracted_text is not None
