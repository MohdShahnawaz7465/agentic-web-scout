# Agentic Web Scout

**Asynchronous web extraction and deterministic structured intelligence API built with FastAPI, `asyncio`, and Pydantic v2.**

[![CI](https://github.com/MohdShahnawaz7465/agentic-web-scout/actions/workflows/ci.yml/badge.svg)](https://github.com/MohdShahnawaz7465/agentic-web-scout/actions/workflows/ci.yml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Live Demo](https://img.shields.io/badge/Live_Demo-Vercel-000000?logo=vercel)](https://agentic-web-scout.vercel.app)
[![Agensi Skill](https://img.shields.io/badge/Agensi.io-Agent_Skill-2EC482)](https://www.agensi.io/skills/agentic-web-scout)

- **Live Web UI Demo:** https://agentic-web-scout.vercel.app
- **Interactive Swagger Docs:** https://agentic-web-scout.vercel.app/docs
- **Health Check:** https://agentic-web-scout.vercel.app/api/v1/health
- **Published `SKILL.md`:** https://www.agensi.io/skills/agentic-web-scout

---

## Screenshots

| Demo UI (`/demo`) | Live Extraction & Step Trace |
| :---: | :---: |
| ![Agentic Web Scout Demo UI](docs/assets/01-demo-ui.png) | ![Agentic Web Scout execution trace output](docs/assets/02-demo-result.png) |

<div align="center">

| Interactive OpenAPI / Swagger Docs (`/docs`) |
| :---: |
| <img src="docs/assets/03-swagger-docs.png" alt="Agentic Web Scout Swagger UI docs" width="760"> |

</div>

---

## What It Does

Agentic Web Scout fetches **1–5 public HTTP(S) URLs concurrently**, validates every host and redirect hop against SSRF rules, strips boilerplate HTML chrome, and returns deterministic, schema-validated JSON containing emails, pricing mentions, high-signal links, and ranked domain keywords—with **no paid LLM API key required**.

- **Bounded parallel scraping:** `asyncio.Semaphore(MAX_SCRAPE_CONCURRENCY)` + `asyncio.gather` over a reused `httpx.AsyncClient` connection pool.
- **Hardened SSRF & stream guards:** Non-blocking `loop.getaddrinfo()` checks across redirects (up to `MAX_REDIRECTS`), blocking non-HTTP(S) schemes, embedded credentials, `localhost`/`.local`, private/loopback/link-local (`169.254.169.254`), and IPv4-mapped IPv6 addresses, plus `Content-Type` filtering and a streaming `MAX_RESPONSE_BYTES` (2 MiB) cap.
- **Deterministic entity extraction:** Captures `mailto:` links, footer/body emails, currency price mentions (`$`, `₹`, `€`, `£`), high-signal paths (`/pricing`, `/docs`, `/contact`, etc.), and stopword-filtered keyword frequencies.
- **Optional schema projection:** `extract_schema` maps custom output field names onto extracted entities cleanly.
- **Production hygiene:** Explicit CORS (`ALLOWED_ORIGINS`), security response headers, per-IP sliding-window rate limiting (`429` + `Retry-After`), structured logging, Pydantic v2 bounds, multi-stage non-root `Dockerfile`, and offline CI tests.

---

## Architecture

```mermaid
flowchart LR
  UI["Demo UI<br/>(app/static: index.html, styles.css, app.js)"] -->|"POST /api/v1/agent/run"| MW["FastAPI Middleware<br/>(CORS, Rate Limit, Security Headers)"]
  MW --> AG["WebScoutAgent<br/>(asyncio.Semaphore + gather)"]
  AG --> SC["AsyncWebScraper<br/>(Async DNS SSRF Guard + Stream Cap)"]
  SC --> EXT["Deterministic Extractor<br/>(Emails, Prices, Links, Keywords, Schema)"]
  EXT --> RES["Typed Pydantic v2 JSON Response<br/>+ Step Execution Trace"]
```

> **Note on mode:** This service intentionally runs in **`deterministic`** mode (`mode: "deterministic"` in responses) using regex, HTML structure, and frequency-ranked extraction—no LLM API key is required or called by the FastAPI server. For LLM-driven tool workflows, use the companion **`SKILL.md`** package on [Agensi.io](https://www.agensi.io/skills/agentic-web-scout).

---

## Project Structure

```text
agentic-web-scout/
├── api/
│   └── index.py                # Vercel Python entrypoint
├── app/
│   ├── api/routes.py           # /health, /extract, /agent/run endpoints
│   ├── core/
│   │   ├── config.py           # Pydantic v2 BaseSettings & structured logging
│   │   └── rate_limit.py       # Thread-safe sliding-window rate limiter
│   ├── schemas/models.py       # Typed request/response models with strict bounds
│   ├── services/
│   │   ├── agent.py            # Bounded parallel WebScoutAgent + schema projection
│   │   └── scraper.py          # Async SSRF-guarded streaming HTML scraper
│   ├── static/
│   │   ├── index.html          # Semantic demo UI, SEO/OG tags, SVG favicon, ARIA
│   │   ├── styles.css          # Warm minimalist theme
│   │   └── app.js              # Form validation, trace/JSON views, clipboard fallback
│   └── main.py                 # FastAPI app, lifespan cleanup, middleware
├── tests/
│   ├── test_api.py             # Offline endpoint, CORS, SSRF, and 429 tests
│   ├── test_scraper.py         # SSRF matrix, redirect, Content-Type, byte-cap tests
│   └── test_agent.py           # Parallel concurrency, schema projection, partial-failure tests
├── .github/workflows/ci.yml    # Ruff + pytest (with coverage) + JS check + pip-audit
├── Dockerfile                  # Multi-stage non-root build with HEALTHCHECK
├── .dockerignore
├── .env.example
├── pyproject.toml              # Ruff, pytest, mypy & Vercel entrypoint config
├── requirements.txt            # Runtime dependencies only
├── requirements-dev.txt        # Test, lint, type-check & audit tools
├── vercel.json
└── LICENSE                     # MIT License
```

---

## API Reference

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health`, `/api/v1/health` | JSON health check (`status`, `app_name`, `version`, `mode`) |
| `POST` | `/api/v1/extract` | Scrape a single public URL (`403` SSRF, `413` too large, `415` non-text, `422` validation, `502` upstream error) |
| `POST` | `/api/v1/agent/run` | Concurrently extract 1–5 public URLs with step trace and optional `extract_schema` projection |
| `GET` | `/demo` | Interactive browser demo (also served on `/` for `Accept: text/html`) |

### Example Request (`POST /api/v1/agent/run`)

```json
{
  "goal": "Extract pricing mentions and contact emails",
  "target_urls": ["https://example.com"],
  "extract_schema": {
    "pricing": "list",
    "contact": "list",
    "keywords": "list"
  }
}
```

### Example Response

```json
{
  "goal": "Extract pricing mentions and contact emails",
  "status": "completed",
  "mode": "deterministic",
  "steps": [
    {
      "step_number": 1,
      "action": "tool_call:async_scraper",
      "target": "https://example.com/",
      "observation": "Fetched HTTP 200 (1256 chars). Title: 'Example Domain'"
    },
    {
      "step_number": 2,
      "action": "agent_reasoning:entity_synthesis",
      "target": "https://example.com/",
      "observation": "Extracted 0 email(s), 0 price mention(s), 10 topic keyword(s) (10 markers total)."
    }
  ],
  "structured_output": {
    "query_goal": "Extract pricing mentions and contact emails",
    "sources_analyzed_count": 1,
    "results": [],
    "status": "success"
  },
  "execution_time_seconds": 0.214,
  "completed_at": "2026-12-30T00:00:00Z"
}
```

---

## Quickstart (Local)

```bash
git clone https://github.com/MohdShahnawaz7465/agentic-web-scout.git
cd agentic-web-scout

python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

- Demo UI: http://localhost:8000/demo
- Swagger UI: http://localhost:8000/docs
- Health Check: http://localhost:8000/api/v1/health

## Docker

```bash
docker build -t agentic-web-scout .
docker run -p 8000:8000 agentic-web-scout
```

Uses a multi-stage `python:3.12-slim` image running as non-root `appuser` with a built-in `/api/v1/health` `HEALTHCHECK`.

## Testing & Linting

```bash
pip install -r requirements-dev.txt
ruff check app api tests
pytest -v --cov=app --cov-report=term-missing
node --check app/static/app.js
```

All tests run 100% offline with mocked `httpx` transports—no internet access required.

---

## Known Limitations & Roadmap

- **Static HTML only:** JavaScript-heavy SPAs that require client-side rendering are not yet executed; optional headless Playwright adapter is planned.
- **`robots.txt` awareness:** Respecting site-level `robots.txt` directives cleanly (configurable opt-in flag) is on the roadmap.
- **Optional LLM synthesis mode:** Adding an opt-in structured LLM extractor (behind explicit API key flags) alongside the default deterministic mode.
- **Distributed rate limiting:** In-memory rate limiting works per worker/instance; multi-region production deployments should back it with Redis/Upstash.

---

## Contributing, Security & License

- [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [CHANGELOG.md](CHANGELOG.md)
- Released under the [MIT License](LICENSE).
