import pytest
from httpx import AsyncClient

import app.models  # noqa: F401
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
