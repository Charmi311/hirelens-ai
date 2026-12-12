import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint_reports_connected_db_and_demo_integrations(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["integrations"]["gemini"] == "demo"
    assert data["integrations"]["adzuna"] == "demo"
