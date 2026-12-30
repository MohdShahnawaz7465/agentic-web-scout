"""Offline unit tests for AsyncWebScraper and SSRF guards."""

import socket
from unittest.mock import patch

import httpx
import pytest

from app.services.scraper import (
    AsyncWebScraper,
    ResponseTooLargeError,
    SSRFBlockedError,
    UnsupportedContentError,
    validate_public_url,
)


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "ftp://example.com/file",
        "http://user:pass@example.com/",
        "http://localhost:8000/",
        "http://sub.local/",
        "http://127.0.0.1/",
        "http://10.0.0.1/",
        "http://172.16.0.5/",
        "http://192.168.1.10/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
    ],
)
def test_validate_public_url_blocks_unsafe_targets(bad_url: str):
    with pytest.raises(SSRFBlockedError):
        validate_public_url(bad_url)


@pytest.mark.asyncio
async def test_scrape_parses_html_emails_links_and_truncates():
    html = (
        "<html><head><title>Test Product</title>"
        '<meta name="description" content="Fast async API." /></head>'
        '<body><nav><a href="/pricing">Pricing</a></nav>'
        "<main><h1>Hello</h1><p>Plans start at $19/mo. Reach team@example.com today.</p>"
        '<a href="mailto:sales@example.com">Email</a></main>'
        "<footer>Copyright 2026 support@example.com</footer>"
        "<script>alert('ignore')</script></body></html>"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=html, headers={"content-type": "text/html; charset=utf-8"})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as mock_client:
        scraper = AsyncWebScraper(client=mock_client)
        with patch("app.services.scraper.async_validate_public_url", return_value=None):
            res = await scraper.scrape("https://example.com", include_links=True, max_text_length=200)

    assert res.title == "Test Product"
    assert res.status_code == 200
    assert "sales@example.com" in res.metadata["mailto_emails"]
    assert "support@example.com" in res.metadata["mailto_emails"]
    assert "https://example.com/pricing" in res.extracted_links
    assert "alert" not in res.text_content
    assert res.metadata["description"] == "Fast async API."


@pytest.mark.asyncio
async def test_scrape_blocks_redirect_to_private_ip():
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == "https://public.example/go":
            return httpx.Response(302, headers={"location": "http://127.0.0.1/secret"})
        return httpx.Response(200, text="should not be reached")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as mock_client:
        scraper = AsyncWebScraper(client=mock_client)
        with pytest.raises(SSRFBlockedError):
            await scraper.scrape("https://public.example/go")


@pytest.mark.asyncio
async def test_scrape_rejects_binary_content_type():
    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"%PDF-1.7", headers={"content-type": "application/pdf"})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as mock_client:
        scraper = AsyncWebScraper(client=mock_client)
        with patch("app.services.scraper.async_validate_public_url", return_value=None):
            with pytest.raises(UnsupportedContentError):
                await scraper.scrape("https://example.com/file.pdf")


@pytest.mark.asyncio
async def test_scrape_rejects_oversized_body():
    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="a" * 4000, headers={"content-type": "text/html"})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as mock_client:
        scraper = AsyncWebScraper(client=mock_client)
        with (
            patch("app.services.scraper.async_validate_public_url", return_value=None),
            patch("app.services.scraper.settings.MAX_RESPONSE_BYTES", 1024),
        ):
            with pytest.raises(ResponseTooLargeError):
                await scraper.scrape("https://example.com/huge")


def test_validate_public_url_allows_public_ip():
    fake_addr = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]
    with patch("app.services.scraper.socket.getaddrinfo", return_value=fake_addr):
        validate_public_url("https://example.com")
