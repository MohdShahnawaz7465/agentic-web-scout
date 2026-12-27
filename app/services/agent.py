from collections import Counter
from datetime import datetime, timezone
import re
import time
from typing import Any, Dict, List

from app.schemas.models import AgentRunRequest, AgentRunResponse, AgentStep
from app.services.scraper import AsyncWebScraper

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PRICE_RE = re.compile(
    r"(?:[\$₹€£]\s?\d+(?:,\d{3})*(?:\.\d{1,2})?(?:\s?(?:/\s?(?:mo|month|yr|year|seat|user))?)?)",
    re.I,
)
STOPWORDS = {
    "this", "that", "with", "from", "your", "have", "more", "will", "about",
    "they", "their", "what", "when", "where", "which", "were", "been", "into",
    "than", "then", "also", "only", "just", "over", "such", "some", "most",
    "very", "here", "there", "these", "those", "them", "does", "done", "each",
    "make", "like", "time", "read", "learn", "home", "page", "site", "info",
    "free", "help", "click", "open", "view", "back", "next", "menu", "skip",
    "all", "our", "you", "can", "use", "get", "new", "now", "one", "two",
    "how", "why", "who", "for", "and", "the", "are", "not", "but", "out",
    "may", "its", "any", "has", "was", "used", "using", "http", "https",
    "www", "com", "org", "net", "html", "truncated", "copyright", "privacy",
    "terms", "policy", "reserved", "rights", "cookies", "cookie", "sign",
}


class WebScoutAgent:
    """Bounded multi-step web agent for scraping and structured entity synthesis."""

    def __init__(self):
        self.scraper = AsyncWebScraper()

    async def execute_plan(self, request: AgentRunRequest) -> AgentRunResponse:
        start_time = time.time()
        steps: List[AgentStep] = []
        collected_data: List[Dict[str, Any]] = []
        step_counter = 1

        for url_obj in request.target_urls:
            url_str = str(url_obj)

            # Step 1: Tool Execution - Async Scrape
            try:
                scraped = await self.scraper.scrape(url=url_str, include_links=True)
                steps.append(
                    AgentStep(
                        step_number=step_counter,
                        action="tool_call:async_scraper",
                        target=url_str,
                        observation=(
                            f"Fetched HTTP {scraped.status_code} ({scraped.content_length} chars). "
                            f"Title: '{scraped.title}'"
                        ),
                    )
                )
                step_counter += 1

                # Step 2: Structured Entity Synthesis
                mailto_hints = scraped.metadata.get("mailto_emails") or []
                extracted_entities = self._extract_entities_from_text(
                    scraped.text_content,
                    request.goal,
                    extra_emails=mailto_hints,
                )
                high_signal_links = [
                    lnk
                    for lnk in scraped.extracted_links
                    if any(k in lnk.lower() for k in ("pricing", "plan", "contact", "about", "doc", "career", "api", "feature"))
                ][:6]
                description = (
                    scraped.metadata.get("description")
                    or scraped.metadata.get("og:description")
                    or ""
                )
                snippet = (description.strip() or scraped.text_content[:240].strip())
                if len(snippet) > 240:
                    snippet = snippet[:240] + "..."

                collected_data.append(
                    {
                        "source_url": scraped.url,
                        "page_title": scraped.title,
                        "entities": extracted_entities,
                        "high_signal_links": high_signal_links,
                        "summary_snippet": snippet,
                    }
                )

                total_markers = (
                    len(extracted_entities["emails_found"])
                    + len(extracted_entities["price_points"])
                    + len(extracted_entities["key_topics"])
                )
                steps.append(
                    AgentStep(
                        step_number=step_counter,
                        action="agent_reasoning:entity_synthesis",
                        target=scraped.url,
                        observation=(
                            f"Extracted {len(extracted_entities['emails_found'])} email(s), "
                            f"{len(extracted_entities['price_points'])} price mention(s), "
                            f"{len(extracted_entities['key_topics'])} topic keyword(s) "
                            f"({total_markers} markers total)."
                        ),
                    )
                )
                step_counter += 1

            except Exception as exc:
                steps.append(
                    AgentStep(
                        step_number=step_counter,
                        action="tool_error",
                        target=url_str,
                        observation=f"Blocked or failed on {url_str}: {str(exc)}",
                    )
                )
                step_counter += 1

        structured_output = {
            "query_goal": request.goal,
            "sources_analyzed_count": len(collected_data),
            "results": collected_data,
            "status": "success" if collected_data else "partial_failure",
        }

        total_time = round(time.time() - start_time, 3)

        return AgentRunResponse(
            goal=request.goal,
            status="completed" if collected_data else "partial_failure",
            steps=steps,
            structured_output=structured_output,
            execution_time_seconds=total_time,
            completed_at=datetime.now(timezone.utc),
        )

    def _extract_entities_from_text(
        self,
        text: str,
        goal: str,
        extra_emails: List[str] | None = None,
    ) -> Dict[str, Any]:
        """Extract deduplicated emails, price mentions, and frequency-ranked domain keywords."""
        raw_emails = [e.lower() for e in (extra_emails or [])] + [
            e.lower() for e in EMAIL_RE.findall(text)
        ]
        seen_emails: List[str] = []
        for e in raw_emails:
            if e not in seen_emails and not e.endswith((".png", ".jpg", ".svg", ".webp")):
                seen_emails.append(e)

        seen_prices: List[str] = []
        for p in PRICE_RE.findall(text):
            cleaned = re.sub(r"\s+", " ", p).strip()
            if cleaned not in seen_prices:
                seen_prices.append(cleaned)

        words = [
            w.lower()
            for w in re.findall(r"\b[A-Za-z][A-Za-z0-9\-]{3,}\b", text)
            if w.lower() not in STOPWORDS and not w.isdigit()
        ]
        counts = Counter(words)
        top_topics = [w for w, _ in counts.most_common(10)]

        return {
            "emails_found": seen_emails[:8],
            "price_points": seen_prices[:8],
            "key_topics": top_topics,
        }
