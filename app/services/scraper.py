"""Asynchronous web scraper with SSRF guard, streaming byte cap, and client reuse."""

import asyncio
import ipaddress
import logging
import re
import socket
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.schemas.models import ScrapeResponse

logger = logging.getLogger("web_scout.scraper")

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
ALLOWED_CONTENT_TYPES = ("text/html", "application/xhtml+xml", "text/plain")


class SSRFBlockedError(ValueError):
    """Raised when a target URL violates SSRF safety rules."""


class UnsupportedContentError(ValueError):
    """Raised when a target returns non-text/binary content."""


class ResponseTooLargeError(ValueError):
    """Raised when a target response exceeds MAX_RESPONSE_BYTES."""


def _is_non_public_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    # Explicitly inspect IPv4-mapped IPv6 addresses (e.g. ::ffff:127.0.0.1)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _check_url_syntax(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise SSRFBlockedError("Only http:// and https:// URLs are allowed.")
    if parsed.username or parsed.password:
        raise SSRFBlockedError("URLs with embedded credentials are not allowed.")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise SSRFBlockedError("URL is missing a valid hostname.")
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        raise SSRFBlockedError("Private or loopback hosts are blocked.")
    return host


def validate_public_url(url: str) -> None:
    """Synchronous SSRF check (scheme, credentials, hostname, and resolved IP addresses)."""
    host = _check_url_syntax(url)
    try:
        addr_info = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return  # Let httpx surface DNS failures naturally.

    for info in addr_info:
        ip_str = str(info[4][0])
        if _is_non_public_ip(ip_str):
            raise SSRFBlockedError(f"Target host resolves to a non-public IP ({ip_str}).")


async def async_validate_public_url(url: str) -> None:
    """Non-blocking SSRF check using the asyncio event loop's getaddrinfo."""
    host = _check_url_syntax(url)
    loop = asyncio.get_running_loop()
    try:
        addr_info = await loop.getaddrinfo(host, None)
    except socket.gaierror:
        return  # Let httpx surface DNS failures naturally.

    for info in addr_info:
        ip_str = str(info[4][0])
        if _is_non_public_ip(ip_str):
            raise SSRFBlockedError(f"Target host resolves to a non-public IP ({ip_str}).")


class AsyncWebScraper:
    """Asynchronous web scraper with SSRF validation, streaming caps, and connection reuse."""

    def __init__(self, client: httpx.AsyncClient | None = None):
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (compatible; AgenticWebScout/0.2; "
                "+https://github.com/MohdShahnawaz7465/agentic-web-scout)"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }
        self._external_client = client
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._external_client is not None:
            return self._external_client
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=settings.REQUEST_TIMEOUT_SECONDS,
                follow_redirects=False,
                limits=httpx.Limits(
                    max_connections=settings.MAX_SCRAPE_CONCURRENCY * 2,
                    max_keepalive_connections=settings.MAX_SCRAPE_CONCURRENCY,
                ),
            )
        return self._client

    async def aclose(self) -> None:
        """Cleanly closes the internally managed HTTP connection pool."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def _fetch_with_guards(self, url: str) -> tuple[str, int, str]:
        """Follows validated redirects, enforces Content-Type and streaming byte cap."""
        client = self._get_client()
        current_url = url
        max_bytes = settings.MAX_RESPONSE_BYTES

        for _ in range(settings.MAX_REDIRECTS + 1):
            await async_validate_public_url(current_url)
            async with client.stream("GET", current_url, headers=self.headers) as response:
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location")
                    if not location:
                        raise httpx.HTTPStatusError(
                            "Redirect response missing Location header.",
                            request=response.request,
                            response=response,
                        )
                    current_url = urljoin(current_url, location)
                    continue

                response.raise_for_status()

                ctype = (response.headers.get("content-type") or "").split(";")[0].strip().lower()
                if ctype and not any(ctype.startswith(allowed) for allowed in ALLOWED_CONTENT_TYPES):
                    raise UnsupportedContentError(f"Unsupported content type: {ctype}")

                content_length_hdr = response.headers.get("content-length")
                if content_length_hdr and content_length_hdr.isdigit() and int(content_length_hdr) > max_bytes:
                    raise ResponseTooLargeError(f"Response exceeds {max_bytes} byte limit.")

                chunks: list[bytes] = []
                total = 0
                async for chunk in response.aiter_bytes(chunk_size=16384):
                    total += len(chunk)
                    if total > max_bytes:
                        raise ResponseTooLargeError(f"Response body exceeds {max_bytes} byte limit.")
                    chunks.append(chunk)

                encoding = response.encoding or "utf-8"
                body_text = b"".join(chunks).decode(encoding, errors="replace")
                return current_url, response.status_code, body_text

        raise httpx.TooManyRedirects(f"Exceeded maximum of {settings.MAX_REDIRECTS} redirects.")

    async def scrape(
        self,
        url: str,
        include_links: bool = True,
        max_text_length: int = 5000,
    ) -> ScrapeResponse:
        final_url, status_code, html_text = await self._fetch_with_guards(url)
        soup = BeautifulSoup(html_text, "html.parser")

        mailto_emails: list[str] = []
        extracted_links: list[str] = []
        for a_tag in soup.find_all("a", href=True):
            raw_href = a_tag["href"].strip()
            if raw_href.lower().startswith("mailto:"):
                addr = raw_href[7:].split("?")[0].strip().lower()
                if EMAIL_RE.fullmatch(addr) and addr not in mailto_emails:
                    mailto_emails.append(addr)
            elif include_links and raw_href and not raw_href.startswith(("#", "javascript:", "tel:")):
                abs_url = urljoin(final_url, raw_href)
                if (
                    abs_url.startswith(("http://", "https://"))
                    and abs_url not in extracted_links
                    and len(extracted_links) < 25
                ):
                    extracted_links.append(abs_url)

        raw_footer_emails: list[str] = []
        for foot in soup.find_all("footer"):
            for em in EMAIL_RE.findall(foot.get_text(" ", strip=True)):
                em_low = em.lower()
                if em_low not in raw_footer_emails and em_low not in mailto_emails:
                    raw_footer_emails.append(em_low)

        title = soup.title.string.strip() if soup.title and soup.title.string else "No Title"
        metadata: dict[str, Any] = {}
        for meta in soup.find_all("meta"):
            name = meta.get("name") or meta.get("property")
            content = meta.get("content")
            if name and content and len(metadata) < 10:
                metadata[str(name)] = str(content)

        header_emails = (mailto_emails + raw_footer_emails)[:10]
        if header_emails:
            metadata["mailto_emails"] = header_emails

        for element in soup(["script", "style", "noscript", "svg", "header", "footer", "nav"]):
            element.decompose()

        text = soup.get_text(separator=" ", strip=True)
        cleaned_text = re.sub(r"\s+", " ", text).strip()
        if max_text_length > 0 and len(cleaned_text) > max_text_length:
            cleaned_text = cleaned_text[:max_text_length] + " ... [truncated]"

        return ScrapeResponse(
            url=final_url,
            title=title,
            status_code=status_code,
            content_length=len(cleaned_text),
            text_content=cleaned_text,
            extracted_links=extracted_links,
            metadata=metadata,
            scraped_at=datetime.now(timezone.utc),
        )
