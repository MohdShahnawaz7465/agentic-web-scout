"""Bounded parallel multi-URL web scout with deterministic entity synthesis."""

import asyncio
import logging
import re
import time
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from app.core.config import settings
from app.schemas.models import AgentRunRequest, AgentRunResponse, AgentStep
from app.services.scraper import (
    AsyncWebScraper,
    ResponseTooLargeError,
    SSRFBlockedError,
    UnsupportedContentError,
)

logger = logging.getLogger("web_scout.agent")

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PRICE_RE = re.compile(
    r"(?:[\$₹€£]\s?\d+(?:,\d{3})*(?:\.\d{1,2})?(?:\s?(?:/\s?(?:month|mo|year|yr|seat|user))\b)?)",
    re.I,
)
STOPWORDS = frozenset(
    {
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
)
HIGH_SIGNAL_LINK_KEYS = ("pricing", "plan", "contact", "about", "doc", "career", "api", "feature")


class WebScoutAgent:
    """Bounded parallel web agent for scraping and deterministic entity extraction."""

    def __init__(self, scraper: AsyncWebScraper | None = None):
        self.scraper = scraper or AsyncWebScraper()

    async def aclose(self) -> None:
        await self.scraper.aclose()

    async def _process_single_url(
        self,
        semaphore: asyncio.Semaphore,
        url_str: str,
        goal: str,
        extract_schema: dict[str, str] | None,
    ) -> tuple[list[dict[str, str]], dict[str, Any] | None]:
        async with semaphore:
            try:
                scraped = await self.scraper.scrape(url=url_str, include_links=True)
            except (SSRFBlockedError, ResponseTooLargeError, UnsupportedContentError) as exc:
                logger.warning("Blocked or rejected target %s: %s", url_str, exc)
                return (
                    [{"action": "tool_error", "target": url_str, "observation": f"Blocked: {exc}"}],
                    None,
                )
            except Exception as exc:
                logger.warning("Scrape failed for %s: %s", url_str, exc)
                return (
                    [
                        {
                            "action": "tool_error",
                            "target": url_str,
                            "observation": f"Failed to fetch target URL ({type(exc).__name__}).",
                        }
                    ],
                    None,
                )

            mailto_hints = scraped.metadata.get("mailto_emails") or []
            entities = self._extract_entities_from_text(
                scraped.text_content,
                goal,
                extra_emails=mailto_hints,
            )
            high_signal_links = [
                lnk
                for lnk in scraped.extracted_links
                if any(k in lnk.lower() for k in HIGH_SIGNAL_LINK_KEYS)
            ][:6]
            description = (
                scraped.metadata.get("description")
                or scraped.metadata.get("og:description")
                or ""
            )
            snippet = description.strip() or scraped.text_content[:240].strip()
            if len(snippet) > 240:
                snippet = snippet[:240] + "..."

            result: dict[str, Any] = {
                "source_url": scraped.url,
                "page_title": scraped.title,
                "entities": entities,
                "high_signal_links": high_signal_links,
                "summary_snippet": snippet,
            }
            if extract_schema:
                result["projected_schema"] = self._project_schema(
                    extract_schema, entities, high_signal_links, snippet, scraped.title
                )

            total_markers = (
                len(entities["emails_found"])
                + len(entities["price_points"])
                + len(entities["key_topics"])
            )
            trace = [
                {
                    "action": "tool_call:async_scraper",
                    "target": url_str,
                    "observation": (
                        f"Fetched HTTP {scraped.status_code} ({scraped.content_length} chars). "
                        f"Title: '{scraped.title}'"
                    ),
                },
                {
                    "action": "agent_reasoning:entity_synthesis",
                    "target": scraped.url,
                    "observation": (
                        f"Extracted {len(entities['emails_found'])} email(s), "
                        f"{len(entities['price_points'])} price mention(s), "
                        f"{len(entities['key_topics'])} topic keyword(s) "
                        f"({total_markers} markers total)."
                    ),
                },
            ]
            return trace, result

    async def execute_plan(self, request: AgentRunRequest) -> AgentRunResponse:
        """Executes bounded parallel scrapes across all target URLs."""
        start_time = time.perf_counter()
        semaphore = asyncio.Semaphore(max(1, settings.MAX_SCRAPE_CONCURRENCY))

        tasks = [
            self._process_single_url(semaphore, str(url_obj), request.goal, request.extract_schema)
            for url_obj in request.target_urls
        ]
        outcomes = await asyncio.gather(*tasks)

        steps: list[AgentStep] = []
        collected_data: list[dict[str, Any]] = []
        step_num = 1

        for raw_steps, result in outcomes:
            for item in raw_steps:
                steps.append(AgentStep(step_number=step_num, **item))
                step_num += 1
            if result is not None:
                collected_data.append(result)

        elapsed = round(time.perf_counter() - start_time, 3)
        status_label = "completed" if collected_data else "partial_failure"
        logger.info(
            "Agent run finished: status=%s urls=%d succeeded=%d elapsed=%.3fs",
            status_label,
            len(request.target_urls),
            len(collected_data),
            elapsed,
        )

        return AgentRunResponse(
            goal=request.goal,
            status=status_label,
            mode="deterministic",
            steps=steps,
            structured_output={
                "query_goal": request.goal,
                "sources_analyzed_count": len(collected_data),
                "results": collected_data,
                "status": "success" if collected_data else "partial_failure",
            },
            execution_time_seconds=elapsed,
            completed_at=datetime.now(timezone.utc),
        )

    def _project_schema(
        self,
        schema: dict[str, str],
        entities: dict[str, Any],
        high_signal_links: list[str],
        snippet: str,
        title: str,
    ) -> dict[str, Any]:
        """Maps user-requested extract_schema keys onto extracted deterministic fields."""
        projected: dict[str, Any] = {}
        for field in schema:
            low = field.lower()
            if any(k in low for k in ("email", "contact", "mail")):
                projected[field] = entities["emails_found"]
            elif any(k in low for k in ("price", "pricing", "cost", "tier", "plan")):
                projected[field] = entities["price_points"]
            elif any(k in low for k in ("topic", "keyword", "feature", "tech", "tag")):
                projected[field] = entities["key_topics"]
            elif any(k in low for k in ("link", "url", "doc")):
                projected[field] = high_signal_links
            elif "title" in low or "name" in low:
                projected[field] = title
            elif any(k in low for k in ("summary", "desc", "overview")):
                projected[field] = snippet
            else:
                projected[field] = None
        return projected

    def _extract_entities_from_text(
        self,
        text: str,
        goal: str,
        extra_emails: list[str] | None = None,
    ) -> dict[str, Any]:
        """Extracts deduplicated emails, price mentions, and frequency-ranked domain keywords."""
        raw_emails = [e.lower() for e in (extra_emails or [])] + [
            e.lower() for e in EMAIL_RE.findall(text)
        ]
        seen_emails: list[str] = []
        for email in raw_emails:
            if email not in seen_emails and not email.endswith((".png", ".jpg", ".svg", ".webp")):
                seen_emails.append(email)

        seen_prices: list[str] = []
        for price in PRICE_RE.findall(text):
            cleaned = re.sub(r"\s+", " ", price).strip()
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
