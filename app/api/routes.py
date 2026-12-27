from fastapi import APIRouter, HTTPException, status
from app.schemas.models import (
    ScrapeRequest,
    ScrapeResponse,
    AgentRunRequest,
    AgentRunResponse,
    HealthResponse,
)
from app.services.scraper import AsyncWebScraper
from app.services.agent import WebScoutAgent
from app.core.config import settings
from datetime import datetime, timezone

router = APIRouter()
scraper_service = AsyncWebScraper()
agent_service = WebScoutAgent()


@router.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    """Health check endpoint to verify service uptime and configuration."""
    return HealthResponse(
        status="healthy",
        app_name=settings.PROJECT_NAME,
        version=settings.VERSION,
        timestamp=datetime.now(timezone.utc),
    )


@router.post("/extract", response_model=ScrapeResponse, tags=["Scraping"])
async def scrape_url(request: ScrapeRequest):
    """Scrapes a target webpage asynchronously, strips boilerplate DOM, and returns sanitized text."""
    try:
        return await scraper_service.scrape(
            url=str(request.url),
            include_links=request.include_links,
            max_text_length=request.max_text_length or 5000,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch or parse target URL: {str(exc)}",
        )


@router.post("/agent/run", response_model=AgentRunResponse, tags=["Agentic Workflow"])
async def run_agent(request: AgentRunRequest):
    """Executes a multi-step autonomous agent workflow over a set of target URLs."""
    if not request.target_urls:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least 1 target URL.",
        )
    if len(request.target_urls) > 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 5 target URLs allowed per run.",
        )
    try:
        return await agent_service.execute_plan(request)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Agent workflow encountered an error: {str(exc)}",
        )
