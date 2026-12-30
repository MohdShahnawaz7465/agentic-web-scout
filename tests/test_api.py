"""Offline FastAPI endpoint, validation, CORS, rate-limit, and SSRF tests."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app, rate_limiter
from app.schemas.models import ScrapeResponse
from app.services.scraper import ResponseTooLargeError, SSRFBlockedError, UnsupportedContentError


@pytest.fixture(autouse=True)
def _reset_limiter():
    rate_limiter.reset()


def _sample_scrape(url: str = "https://example.com/") -> ScrapeResponse:
    return ScrapeResponse(
        url=url,
        title="Example Domain",
        status_code=200,
        content_length=80,
        text_content="Example platform pricing $10/mo contact hi@example.com for API documentation.",
        extracted_links=["https://example.com/pricing", "https://example.com/docs"],
        metadata={"mailto_emails": ["hi@example.com"], "description": "Example summary."},
        scraped_at=datetime.now(timezone.utc),
    )


@pytest.mark.asyncio
async def test_root_and_health_endpoints():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        root = await client.get("/")
        h1 = await client.get("/api/v1/health")
        h2 = await client.get("/health")
    assert root.status_code == 200
    assert root.json()["mode"] == "deterministic"
    for h in (h1, h2):
        assert h.status_code == 200
        assert h.json()["status"] == "healthy"
        assert h.json()["version"] == "0.2.0"


@pytest.mark.asyncio
async def test_security_headers_and_cors():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        ok = await client.get("/api/v1/health", headers={"Origin": "https://agentic-web-scout.vercel.app"})
        bad = await client.get("/api/v1/health", headers={"Origin": "https://evil.example.com"})
    assert ok.headers["X-Content-Type-Options"] == "nosniff"
    assert ok.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert ok.headers["access-control-allow-origin"] == "https://agentic-web-scout.vercel.app"
    assert "access-control-allow-origin" not in bad.headers


@pytest.mark.asyncio
async def test_demo_ui_and_split_static_assets():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        demo = await client.get("/demo")
        browser_root = await client.get("/", headers={"Accept": "text/html"})
        css = await client.get("/static/styles.css")
        js = await client.get("/static/app.js")
    assert demo.status_code == 200 and "/static/styles.css" in demo.text and "/static/app.js" in demo.text
    assert browser_root.status_code == 200 and "text/html" in browser_root.headers["content-type"]
    assert css.status_code == 200 and js.status_code == 200


@pytest.mark.asyncio
async def test_agent_run_contract_offline():
    with patch("app.api.routes.scraper_service.scrape", new=AsyncMock(return_value=_sample_scrape())):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/agent/run",
                json={"goal": "Extract pricing and contact email", "target_urls": ["https://example.com"]},
            )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "completed"
    assert data["mode"] == "deterministic"
    assert len(data["steps"]) == 2
    assert "hi@example.com" in data["structured_output"]["results"][0]["entities"]["emails_found"]


@pytest.mark.asyncio
async def test_ssrf_blocks_localhost_on_agent_and_extract():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        agent_resp = await client.post(
            "/api/v1/agent/run",
            json={"goal": "test ssrf", "target_urls": ["http://127.0.0.1:8000/"]},
        )
        extract_resp = await client.post("/api/v1/extract", json={"url": "http://127.0.0.1:8000/"})
    assert agent_resp.status_code == 200
    assert agent_resp.json()["status"] == "partial_failure"
    assert agent_resp.json()["steps"][0]["action"] == "tool_error"
    assert extract_resp.status_code == 403


@pytest.mark.asyncio
async def test_extract_maps_errors_and_validates_bounds():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        bad_len = await client.post("/api/v1/extract", json={"url": "https://example.com", "max_text_length": 0})
        assert bad_len.status_code == 422

        with patch("app.api.routes.scraper_service.scrape", new=AsyncMock(side_effect=ResponseTooLargeError("too big"))):
            r413 = await client.post("/api/v1/extract", json={"url": "https://example.com"})
        assert r413.status_code == 413

        with patch("app.api.routes.scraper_service.scrape", new=AsyncMock(side_effect=UnsupportedContentError("pdf"))):
            r415 = await client.post("/api/v1/extract", json={"url": "https://example.com"})
        assert r415.status_code == 415

        with patch("app.api.routes.scraper_service.scrape", new=AsyncMock(side_effect=SSRFBlockedError("blocked"))):
            r403 = await client.post("/api/v1/extract", json={"url": "https://example.com"})
        assert r403.status_code == 403


@pytest.mark.asyncio
async def test_agent_rejects_over_five_urls_via_pydantic():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/agent/run",
            json={"goal": "test cap", "target_urls": [f"https://example.com/{i}" for i in range(6)]},
        )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_rate_limiter_returns_429():
    original = rate_limiter.limit
    rate_limiter.limit = 2
    try:
        with patch("app.api.routes.scraper_service.scrape", new=AsyncMock(return_value=_sample_scrape())):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                assert (await client.post("/api/v1/extract", json={"url": "https://example.com"})).status_code == 200
                assert (await client.post("/api/v1/extract", json={"url": "https://example.com"})).status_code == 200
                blocked = await client.post("/api/v1/extract", json={"url": "https://example.com"})
                assert blocked.status_code == 429
                assert "retry-after" in {k.lower() for k in blocked.headers}
    finally:
        rate_limiter.limit = original
