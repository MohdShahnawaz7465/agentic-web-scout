import ipaddress
import re
import socket
from datetime import datetime, timezone
from typing import Any, Dict, List
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.schemas.models import ScrapeResponse

MAX_REDIRECTS = 3
EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")


def validate_public_url(url: str) -> None:
    """Reject non-http(s) schemes and private/loopback/link-local targets (SSRF guard)."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http:// and https:// URLs are allowed.")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ValueError("URL is missing a valid hostname.")
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        raise ValueError("Private or loopback hosts are blocked.")

    try:
        addr_info = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return  # Let httpx report the DNS/fetch error naturally.

    for info in addr_info:
        ip_str = info[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise ValueError(f"Target host resolves to a non-public IP ({ip_str}).")


class AsyncWebScraper:
    """Asynchronous web scraper with SSRF checks, DOM sanitation, and metadata extraction."""

    def __init__(self):
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/126.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }

    async def scrape(self, url: str, include_links: bool = True, max_text_length: int = 5000) -> ScrapeResponse:
        current_url = url
        validate_public_url(current_url)

        async with httpx.AsyncClient(
            timeout=settings.REQUEST_TIMEOUT_SECONDS,
            follow_redirects=False,
        ) as client:
            response = None
            for _ in range(MAX_REDIRECTS + 1):
                response = await client.get(current_url, headers=self.headers)
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location")
                    if not location:
                        break
                    current_url = urljoin(current_url, location)
                    validate_public_url(current_url)
                    continue
                break

            assert response is not None
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")

            # Capture mailto: emails and navigation/page links BEFORE stripping nav/footer
            mailto_emails: List[str] = []
            extracted_links: List[str] = []
            for a_tag in soup.find_all("a", href=True):
                raw_href = a_tag["href"].strip()
                if raw_href.lower().startswith("mailto:"):
                    addr = raw_href[7:].split("?")[0].strip().lower()
                    if EMAIL_RE.fullmatch(addr) and addr not in mailto_emails:
                        mailto_emails.append(addr)
                elif include_links and raw_href and not raw_href.startswith(("#", "javascript:", "tel:")):
                    abs_url = urljoin(current_url, raw_href)
                    if abs_url.startswith(("http://", "https://")) and abs_url not in extracted_links:
                        extracted_links.append(abs_url)
                        if len(extracted_links) >= 25:
                            continue

            # Capture raw page email hints from footer/body before stripping chrome
            raw_footer_emails: List[str] = []
            for foot in soup.find_all("footer"):
                for em in EMAIL_RE.findall(foot.get_text(" ", strip=True)):
                    em_low = em.lower()
                    if em_low not in raw_footer_emails and em_low not in mailto_emails:
                        raw_footer_emails.append(em_low)

            # Extract title & meta tags before decomposing noise
            title = soup.title.string.strip() if soup.title and soup.title.string else "No Title"
            metadata: Dict[str, Any] = {}
            for meta in soup.find_all("meta"):
                name = meta.get("name") or meta.get("property")
                content = meta.get("content")
                if name and content and len(metadata) < 10:
                    metadata[str(name)] = str(content)

            all_header_emails = (mailto_emails + raw_footer_emails)[:10]
            if all_header_emails:
                metadata["mailto_emails"] = all_header_emails

            # Strip noise elements for clean body copy
            for element in soup(["script", "style", "noscript", "svg", "header", "footer", "nav"]):
                element.decompose()

            text = soup.get_text(separator=" ", strip=True)
            cleaned_text = re.sub(r"\s+", " ", text).strip()
            if max_text_length and len(cleaned_text) > max_text_length:
                cleaned_text = cleaned_text[:max_text_length] + " ... [truncated]"

            return ScrapeResponse(
                url=current_url,
                title=title,
                status_code=response.status_code,
                content_length=len(cleaned_text),
                text_content=cleaned_text,
                extracted_links=extracted_links[:25],
                metadata=metadata,
                scraped_at=datetime.now(timezone.utc),
            )
