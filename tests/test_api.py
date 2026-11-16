import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app


@pytest.mark.asyncio
async def test_root_endpoint():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/")
    assert response.status_code == 200
    assert "documentation" in response.json()


@pytest.mark.asyncio
async def test_health_endpoint():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "app_name" in data


@pytest.mark.asyncio
async def test_agent_run_contract():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        payload = {
            "goal": "Extract technology stack and pricing details",
            "target_urls": ["https://example.com"],
        }
        response = await client.post("/api/v1/agent/run", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["goal"] == payload["goal"]
    assert "steps" in data
    assert "structured_output" in data
