"""Offline unit tests for parallel WebScoutAgent execution and entity synthesis."""

import asyncio
from datetime import datetime, timezone

import pytest

from app.schemas.models import AgentRunRequest, ScrapeResponse
from app.services.agent import WebScoutAgent
from app.services.scraper import SSRFBlockedError


class FakeScraper:
    def __init__(self, delay: float = 0.0):
        self.delay = delay
        self.in_flight = 0
        self.max_in_flight = 0

    async def scrape(self, url: str, include_links: bool = True, max_text_length: int = 5000) -> ScrapeResponse:
        if "blocked" in url:
            raise SSRFBlockedError("Target host resolves to a non-public IP (127.0.0.1).")
        self.in_flight += 1
        self.max_in_flight = max(self.max_in_flight, self.in_flight)
        try:
            if self.delay:
                await asyncio.sleep(self.delay)
            return ScrapeResponse(
                url=url,
                title=f"Page {url}",
                status_code=200,
                content_length=120,
                text_content="Enterprise plans start at $49/mo and ₹1999/month. Contact ops@acme.io for enterprise API docs.",
                extracted_links=[f"{url.rstrip('/')}/pricing", f"{url.rstrip('/')}/blog", f"{url.rstrip('/')}/docs"],
                metadata={"mailto_emails": ["hello@acme.io"], "description": "Acme developer platform."},
                scraped_at=datetime.now(timezone.utc),
            )
        finally:
            self.in_flight -= 1

    async def aclose(self) -> None:
        return None


@pytest.mark.asyncio
async def test_agent_executes_urls_in_parallel_and_projects_schema():
    fake = FakeScraper(delay=0.05)
    agent = WebScoutAgent(scraper=fake)
    req = AgentRunRequest(
        goal="Extract pricing and contact emails",
        target_urls=["https://a.example", "https://b.example", "https://c.example"],
        extract_schema={"pricing": "list", "contact": "list", "keywords": "list", "docs": "list", "unknown": "str"},
    )
    res = await agent.execute_plan(req)

    assert res.status == "completed"
    assert res.mode == "deterministic"
    assert fake.max_in_flight >= 2
    assert res.structured_output["sources_analyzed_count"] == 3

    first = res.structured_output["results"][0]
    assert first["source_url"] == "https://a.example/"
    assert "hello@acme.io" in first["entities"]["emails_found"]
    assert "ops@acme.io" in first["entities"]["emails_found"]
    assert any("$49/mo" in p for p in first["entities"]["price_points"])
    assert any("₹1999/month" in p for p in first["entities"]["price_points"])
    assert "https://a.example/pricing" in first["high_signal_links"]
    assert "https://a.example/blog" not in first["high_signal_links"]

    proj = first["projected_schema"]
    assert proj["contact"] == first["entities"]["emails_found"]
    assert proj["pricing"] == first["entities"]["price_points"]
    assert proj["unknown"] is None


@pytest.mark.asyncio
async def test_agent_handles_partial_failure_cleanly():
    agent = WebScoutAgent(scraper=FakeScraper())
    req = AgentRunRequest(
        goal="Extract contacts",
        target_urls=["https://good.example", "https://blocked.example"],
    )
    res = await agent.execute_plan(req)
    assert res.status == "completed"
    assert res.structured_output["sources_analyzed_count"] == 1
    assert any(s.action == "tool_error" for s in res.steps)
