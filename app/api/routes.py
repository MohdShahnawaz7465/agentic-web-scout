"""REST API routes for Agentic Web Scout."""

import logging
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.schemas.models import (
    AgentRunRequest,
    AgentRunResponse,
    HealthResponse,
    ScrapeRequest,
    ScrapeResponse,
)
from app.services.agent import WebScoutAgent
from app.services.scraper import (
    AsyncWebScraper,
    ResponseTooLargeError,
    SSRFBlockedError,
    UnsupportedContentError,
)

logger = logging.getLogger("web_scout.api")

router = APIRouter()
scraper_service = AsyncWebScraper()
agent_service = WebScoutAgent(scraper=scraper_service)


@router.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check() -> HealthResponse:
    """Health check endpoint to verify service uptime and version."""
    return HealthResponse(
        status="healthy",
        app_name=settings.PROJECT_NAME,
        version=settings.VERSION,
        mode="deterministic",
        timestamp=datetime.now(timezone.utc),
    )


@router.post("/extract", response_model=ScrapeResponse, tags=["Scraping"])
async def scrape_url(request: ScrapeRequest) -> ScrapeResponse:
    """Scrapes a public webpage asynchronously with SSRF and response-size guards."""
    try:
        return await scraper_service.scrape(
            url=str(request.url),
            include_links=request.include_links,
            max_text_length=request.max_text_length,
        )
    except SSRFBlockedError as exc:
        logger.warning("SSRF blocked on /extract: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except ResponseTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except UnsupportedContentError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=str(exc),
        ) from exc
    except httpx.HTTPError as exc:
        logger.warning("Upstream fetch failed for %s: %s", request.url, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to fetch target URL from upstream server.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error during /extract")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to parse target URL.",
        ) from exc


@router.post("/agent/run", response_model=AgentRunResponse, tags=["Agentic Workflow"])
async def run_agent(request: AgentRunRequest) -> AgentRunResponse:
    """Executes bounded parallel scraping and deterministic entity synthesis."""
    try:
        return await agent_service.execute_plan(request)
    except Exception as exc:
        logger.exception("Agent workflow error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Agent workflow encountered an unexpected error.",
        ) from exc
