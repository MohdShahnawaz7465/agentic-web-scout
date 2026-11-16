from pydantic import BaseModel, HttpUrl, Field
from typing import List, Dict, Any, Optional
from datetime import datetime


class ScrapeRequest(BaseModel):
    url: HttpUrl = Field(..., description="Target webpage URL to scrape and parse")
    include_links: bool = Field(default=True, description="Whether to extract outlinks")
    max_text_length: Optional[int] = Field(default=5000, description="Max character length for extracted content")


class ScrapeResponse(BaseModel):
    url: str
    title: str
    status_code: int
    content_length: int
    text_content: str
    extracted_links: List[str]
    metadata: Dict[str, Any]
    scraped_at: datetime


class AgentRunRequest(BaseModel):
    goal: str = Field(..., description="Target extraction goal e.g. 'Extract company name, pricing, and features'")
    target_urls: List[HttpUrl] = Field(..., description="List of URLs for the agent to inspect")
    extract_schema: Optional[Dict[str, str]] = Field(
        default=None, 
        description="Optional schema mapping e.g. {'pricing': 'string', 'features': 'list'}"
    )


class AgentStep(BaseModel):
    step_number: int
    action: str
    target: str
    observation: str


class AgentRunResponse(BaseModel):
    goal: str
    status: str
    steps: List[AgentStep]
    structured_output: Dict[str, Any]
    execution_time_seconds: float
    completed_at: datetime


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    timestamp: datetime
