import httpx
from bs4 import BeautifulSoup
from typing import Dict, Any, List
from datetime import datetime, timezone
import re
from app.schemas.models import ScrapeResponse
from app.core.config import settings


class AsyncWebScraper:
    """Production-grade asynchronous web scraper with DOM sanitation and metadata extraction."""

    def __init__(self):
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }

    async def scrape(self, url: str, include_links: bool = True, max_text_length: int = 5000) -> ScrapeResponse:
        async with httpx.AsyncClient(timeout=settings.REQUEST_TIMEOUT_SECONDS, follow_redirects=True) as client:
            response = await client.get(url, headers=self.headers)
            response.raise_for_status()

            html = response.text
            soup = BeautifulSoup(html, "html.parser")

            # Remove noise scripts, styles, iframes
            for element in soup(["script", "style", "noscript", "svg", "header", "footer", "nav"]):
                element.decompose()

            # Extract title
            title = soup.title.string.strip() if soup.title and soup.title.string else "No Title"

            # Extract clean text
            text = soup.get_text(separator=" ", strip=True)
            cleaned_text = re.sub(r"\s+", " ", text).strip()
            if max_text_length and len(cleaned_text) > max_text_length:
                cleaned_text = cleaned_text[:max_text_length] + " ... [truncated]"

            # Extract outlinks
            extracted_links: List[str] = []
            if include_links:
                for a_tag in soup.find_all("a", href=True):
                    href = a_tag["href"]
                    if href.startswith("http://") or href.startswith("https://"):
                        if href not in extracted_links:
                            extracted_links.append(href)
                            if len(extracted_links) >= 25:
                                break

            # Extract meta tags
            metadata: Dict[str, Any] = {}
            for meta in soup.find_all("meta"):
                name = meta.get("name") or meta.get("property")
                content = meta.get("content")
                if name and content and len(metadata) < 10:
                    metadata[str(name)] = str(content)

            return ScrapeResponse(
                url=url,
                title=title,
                status_code=response.status_code,
                content_length=len(cleaned_text),
                text_content=cleaned_text,
                extracted_links=extracted_links,
                metadata=metadata,
                scraped_at=datetime.now(timezone.utc),
            )
