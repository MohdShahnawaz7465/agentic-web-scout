from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    PROJECT_NAME: str = "Agentic Web Scout"
    VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"
    
    # Optional LLM API Key (works in local mock/heuristic mode when absent)
    GEMINI_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    
    REQUEST_TIMEOUT_SECONDS: int = 20
    MAX_SCRAPE_CONCURRENCY: int = 5

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
