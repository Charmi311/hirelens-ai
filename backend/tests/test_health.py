import pytest
from httpx import AsyncClient

import app.models  # noqa: F401
from app.core.config import get_settings
from app.db.base import Base


@pytest.mark.asyncio
async def test_health_endpoint_reports_connected_db_and_demo_integrations(
    client: AsyncClient,
) -> None:
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["integrations"]["gemini"] == "demo"
    assert data["integrations"]["adzuna"] == "demo"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("external_mode", "gemini_key", "expected_gemini_mode"),
    [
        ("demo", "AIzaSyRealBackendSecretKey987654", "demo"),
        ("auto", "", "demo"),
        ("auto", "your_gemini_api_key_here", "demo"),
        ("auto", "AIzaSyRealBackendSecretKey987654", "live"),
        ("live", "", "unconfigured"),
        ("live", "your_gemini_api_key_here", "unconfigured"),
        ("live", "AIzaSyRealBackendSecretKey987654", "live"),
    ],
)
async def test_health_endpoint_gemini_mode_consistency(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    external_mode: str,
    gemini_key: str,
    expected_gemini_mode: str,
) -> None:
    monkeypatch.setenv("EXTERNAL_MODE", external_mode)
    monkeypatch.setenv("GEMINI_API_KEY", gemini_key)
    get_settings.cache_clear()
    try:
        response = await client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["database"] == "connected"
        assert data["external_mode"] == external_mode
        assert data["integrations"]["gemini"] == expected_gemini_mode
    finally:
        get_settings.cache_clear()


def test_metadata_registers_all_expected_tables() -> None:
    expected = {
        "users",
        "refresh_tokens",
        "user_profiles",
        "resumes",
        "resume_analyses",
        "resume_skills",
        "skills",
        "user_skills",
        "jobs",
        "job_requirements",
        "job_matches",
        "interviews",
        "interview_questions",
        "interview_answers",
        "interview_evaluations",
        "learning_roadmaps",
        "learning_resources",
        "dsa_questions",
        "code_submissions",
        "user_progress",
    }
    assert expected.issubset(set(Base.metadata.tables.keys()))
