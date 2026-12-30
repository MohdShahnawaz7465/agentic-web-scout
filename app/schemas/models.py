"""Pydantic v2 request and response schemas for Agentic Web Scout."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, HttpUrl


class ScrapeRequest(BaseModel):
    url: HttpUrl = Field(..., description="Public HTTP(S) target webpage URL to scrape and parse")
    include_links: bool = Field(default=True, description="Whether to extract discovered outlinks")
    max_text_length: int = Field(
        default=5000,
        ge=100,
        le=50000,
        description="Maximum character length of returned body text (100–50,000)",
    )


class ScrapeResponse(BaseModel):
    url: str
    title: str
    status_code: int
    content_length: int
    text_content: str
    extracted_links: list[str]
    metadata: dict[str, Any]
    scraped_at: datetime


class AgentRunRequest(BaseModel):
    goal: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Extraction goal, e.g. 'Extract pricing mentions, contact emails, and core keywords'",
    )
    target_urls: list[HttpUrl] = Field(
        ...,
        min_length=1,
        max_length=5,
        description="1–5 public HTTP(S) URLs to fetch concurrently",
    )
    extract_schema: dict[str, str] | None = Field(
        default=None,
        description=(
            "Optional field mapping to project extracted entities, e.g. "
            "{'pricing': 'list', 'contact': 'list', 'keywords': 'list'}"
        ),
    )


class AgentStep(BaseModel):
    step_number: int
    action: str
    target: str
    observation: str


class AgentRunResponse(BaseModel):
    goal: str
    status: str
    mode: str = "deterministic"
    steps: list[AgentStep]
    structured_output: dict[str, Any]
    execution_time_seconds: float
    completed_at: datetime


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    mode: str = "deterministic"
    timestamp: datetime
