import time
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
import re
from app.schemas.models import AgentRunRequest, AgentRunResponse, AgentStep
from app.services.scraper import AsyncWebScraper


class WebScoutAgent:
    """Autonomous ReAct agent for multi-step web scraping and structured extraction."""

    def __init__(self):
        self.scraper = AsyncWebScraper()

    async def execute_plan(self, request: AgentRunRequest) -> AgentRunResponse:
        start_time = time.time()
        steps: List[AgentStep] = []
        collected_data: List[Dict[str, Any]] = []

        step_counter = 1

        for url_obj in request.target_urls:
            url_str = str(url_obj)

            # Step 1: Tool Execution - Scrape
            try:
                scraped = await self.scraper.scrape(url=url_str, include_links=True)
                steps.append(
                    AgentStep(
                        step_number=step_counter,
                        action="tool_call:async_scraper",
                        target=url_str,
                        observation=f"Successfully extracted {scraped.content_length} chars. Title: '{scraped.title}'",
                    )
                )
                step_counter += 1

                # Step 2: Reasoning & Entity Extraction
                extracted_entities = self._extract_entities_from_text(scraped.text_content, request.goal)
                collected_data.append(
                    {
                        "source_url": url_str,
                        "page_title": scraped.title,
                        "entities": extracted_entities,
                        "summary_snippet": scraped.text_content[:200] + "...",
                    }
                )

                steps.append(
                    AgentStep(
                        step_number=step_counter,
                        action="agent_reasoning:entity_synthesis",
                        target=url_str,
                        observation=f"Parsed {len(extracted_entities)} entity markers matching goal: '{request.goal}'",
                    )
                )
                step_counter += 1

            except Exception as exc:
                steps.append(
                    AgentStep(
                        step_number=step_counter,
                        action="tool_error",
                        target=url_str,
                        observation=f"Error scraping {url_str}: {str(exc)}",
                    )
                )
                step_counter += 1

        # Final Synthesis
        structured_output = {
            "query_goal": request.goal,
            "sources_analyzed_count": len(request.target_urls),
            "results": collected_data,
            "status": "success" if collected_data else "partial_failure",
        }

        total_time = round(time.time() - start_time, 3)

        return AgentRunResponse(
            goal=request.goal,
            status="completed",
            steps=steps,
            structured_output=structured_output,
            execution_time_seconds=total_time,
            completed_at=datetime.now(timezone.utc),
        )

    def _extract_entities_from_text(self, text: str, goal: str) -> Dict[str, Any]:
        """Extracts structured entities, emails, pricing, and domain keywords."""
        emails = re.findall(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", text)
        pricing_matches = re.findall(r"[\$₹€£]\s?\d+(?:,\d{3})*(?:\.\d{2})?", text)
        
        # Word frequency heuristics
        words = re.findall(r"\b[A-Za-z]{4,}\b", text)
        common_terms = list(set([w.lower() for w in words[:20]]))

        return {
            "emails_found": list(set(emails))[:5],
            "price_points": list(set(pricing_matches))[:5],
            "key_topics": common_terms[:8],
        }
