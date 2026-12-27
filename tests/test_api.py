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


@pytest.mark.asyncio
async def test_demo_ui_endpoint():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/demo")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Agentic Web Scout" in response.text

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        browser_root = await client.get("/", headers={"Accept": "text/html"})
    assert browser_root.status_code == 200
    assert "text/html" in browser_root.headers["content-type"]


@pytest.mark.asyncio
async def test_ssrf_blocks_localhost():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/agent/run",
            json={"goal": "test ssrf", "target_urls": ["http://127.0.0.1:8000/"]},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "partial_failure"
    assert data["steps"][0]["action"] == "tool_error"
    assert "non-public" in data["steps"][0]["observation"].lower() or "blocked" in data["steps"][0]["observation"].lower()


@pytest.mark.asyncio
async def test_agent_rejects_over_five_urls():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/agent/run",
            json={
                "goal": "test cap",
                "target_urls": [f"https://example.com/{i}" for i in range(6)],
            },
        )
    assert response.status_code == 400
