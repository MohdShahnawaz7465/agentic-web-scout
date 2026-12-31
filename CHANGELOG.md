# Changelog

All notable changes to Agentic Web Scout are documented in this file.

## [0.2.1] - 2026-12-31

### Fixed & Added
- Changed `[tool.vercel].entrypoint` in `pyproject.toml` from `"api/index.py:app"` to dotted module syntax `"api.index:app"` to fix Vercel Python runtime invocation.
- Captured real UI screenshots (`docs/assets/01-demo-ui.png`, `02-demo-result.png`, `03-swagger-docs.png`) and embedded a **Screenshots** gallery in `README.md`.

## [0.2.0] - 2026-12-30

### Security & Reliability
- Added MIT `LICENSE` file (fixing broken README badge link).
- Switched SSRF DNS lookup to non-blocking `loop.getaddrinfo()`, added embedded-credential blocking and explicit IPv4-mapped IPv6 checks (`app/services/scraper.py`).
- Replaced full-body `client.get()` with streaming `client.stream()`, `Content-Type` allowlist, and `MAX_RESPONSE_BYTES` (2 MiB) cap.
- Reused `httpx.AsyncClient` connection pool closed cleanly via FastAPI `lifespan`.
- Restricted CORS via `ALLOWED_ORIGINS` (never pairing `*` with `allow_credentials=True`).
- Added security response headers and per-IP `SlidingWindowRateLimiter` (`429` + `Retry-After`).
- Mapped SSRF/size/content errors to HTTP `403`/`413`/`415` on `/api/v1/extract` and stopped leaking raw `str(exc)` strings.
- Enforced Pydantic v2 bounds on `ScrapeRequest.max_text_length` (`100..50000`) and `AgentRunRequest` (`goal` length, `target_urls` `1..5`).

### Added & Changed
- Implemented genuine **parallel** multi-URL scraping with `asyncio.Semaphore(settings.MAX_SCRAPE_CONCURRENCY)` + `asyncio.gather` in `app/services/agent.py`.
- Activated `AgentRunRequest.extract_schema` via deterministic schema projection (`projected_schema`).
- Migrated `app/core/config.py` to Pydantic v2 `SettingsConfigDict`, removed unused dead LLM keys, and added structured `logging` + `.env.example`.
- Split `app/static/index.html` into `index.html`, `styles.css`, and `app.js` with SEO/OG tags, inline SVG favicon, ARIA roles, clipboard error fallback, and live version badge from `/api/v1/health`.
- Replaced single-stage root `Dockerfile` with a true multi-stage non-root build + `HEALTHCHECK` + `.dockerignore`.
- Split `requirements-dev.txt`, added `pyproject.toml`, `.gitattributes`, GitHub Actions CI, `CONTRIBUTING.md`, `SECURITY.md`, PR/issue templates, and full offline test suite (`test_api.py`, `test_scraper.py`, `test_agent.py`).
- Rewrote `README.md` with Mermaid diagram and accurate deterministic-mode documentation.

## [0.1.0] - 2026-11-16
- Initial FastAPI release with deterministic web extraction, SSRF guard, Vercel deployment, and demo UI.
