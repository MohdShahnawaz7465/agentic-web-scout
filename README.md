# Agentic Web Scout ⚡🕷️

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python)](https://python.org)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?style=flat-square&logo=pydantic)](https://pydantic.dev)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg?style=flat-square)](LICENSE)
[![Live Demo](https://img.shields.io/badge/Live_Demo-Vercel-000000?style=flat-square&logo=vercel&logoColor=white)](https://agentic-web-scout.vercel.app)
[![Live Skill on Agensi.io](https://img.shields.io/badge/Agensi.io-Live_Agent_Skill-2EC482?style=flat-square)](https://www.agensi.io/skills/agentic-web-scout)

An asynchronous, production-grade autonomous agent and web intelligence engine built with **FastAPI**, **asyncio**, and **Pydantic v2**. Designed to plan multi-step web crawls, bypass anti-scraping noise, extract structured entities (pricing, contacts, domain keywords), and output clean JSON for downstream LLM reasoning.

**Live Interactive Demo:** [agentic-web-scout.vercel.app](https://agentic-web-scout.vercel.app) · **API Docs:** [/docs](https://agentic-web-scout.vercel.app/docs) · **Agensi Skill:** [agensi.io/skills/agentic-web-scout](https://www.agensi.io/skills/agentic-web-scout)

---

## 🌟 Key Features

- **Asynchronous ReAct Agent Loop**: Executes goal-driven multi-step plans with explicit tool calls (`tool_call:async_scraper`), observations, and entity synthesis steps.
- **Async High-Throughput Scraper**: Built with `httpx` and `BeautifulSoup4` for parallel non-blocking page crawling, HTML sanitization, and structured parsing.
- **Pydantic v2 Validation**: Strict typing and request/response serialization with built-in URL validation.
- **Automated Entity Synthesis**: Intelligent extraction of pricing models, email contacts, and semantic domain keywords.
- **Production-Ready Architecture**: Clean modular layout (`core/`, `api/`, `schemas/`, `services/`), Docker support, and automatic interactive Swagger/OpenAPI docs.

---

## 🧩 Use as an AI Agent Skill (Agensi.io)

Agentic Web Scout is also published as a free, security-reviewed **`SKILL.md`** package on **[Agensi.io](https://www.agensi.io/skills/agentic-web-scout)** — compatible with Claude Code, Cursor, Codex CLI, Gemini CLI, and other `SKILL.md` agents.

- **Zero API-key setup**: Connects directly with Agensi's built-in **Firecrawl** (site mapping) and **ScrapeGraphAI** (structured web search & extraction) tools.
- **Grounded output**: Bounded multi-step crawl protocol returning source-cited pricing tiers, public contact emails, key features, and a strict JSON Schema (`references/output_schema.json`).
- **Live Listing**: [agensi.io/skills/agentic-web-scout](https://www.agensi.io/skills/agentic-web-scout) · **Creator Profile**: [agensi.io/creators/mohd-shahnawaz](https://www.agensi.io/creators/mohd-shahnawaz)

---

## 🏗️ Architecture

```
agentic-web-scout/
├── app/
│   ├── api/
│   │   └── routes.py         # REST endpoints (/agent/run, /scrape, /health)
│   ├── core/
│   │   └── config.py         # Environment variables & Pydantic BaseSettings
│   ├── schemas/
│   │   └── models.py         # Request/Response schemas & Agent step structures
│   ├── services/
│   │   ├── agent.py          # Autonomous WebScoutAgent ReAct execution engine
│   │   └── scraper.py        # Asynchronous non-blocking web crawler
│   ├── __init__.py
│   └── main.py               # FastAPI application factory & CORS configuration
├── tests/
│   └── test_api.py           # Pytest test suites
├── Dockerfile                # Multi-stage production container setup
├── requirements.txt          # Pinned dependencies
└── README.md
```

---

## 🚀 Quickstart

### 1. Clone & Set Up Virtual Environment

```bash
git clone https://github.com/MohdShahnawaz7465/agentic-web-scout.git
cd agentic-web-scout

python -m venv venv
# Windows:
.\venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Run the Development Server

```bash
uvicorn app.main:app --reload --port 8000
```

The API will be live at:
* **Interactive Live Web UI Demo**: [http://localhost:8000/demo](http://localhost:8000/demo) *(also served on `/` in browsers; JSON API clients still receive JSON)*
* **Interactive Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
* **ReDoc Documentation**: [http://localhost:8000/redoc](http://localhost:8000/redoc)

## Security & Extraction Notes
- **SSRF guard**: Blocks non-HTTP(S) schemes, `localhost`, `.local`, private, loopback, and link-local IP targets (including on redirects up to 3 hops).
- **URL cap**: Up to 5 target URLs per `/api/v1/agent/run` request.
- **Deterministic mode**: Extracts `mailto:` / footer / body emails, price mentions, high-signal links (`/pricing`, `/contact`, `/docs`, etc.), and stopword-filtered frequency-ranked keywords with no paid LLM key required.

---

## 📡 API Endpoints

### Run Autonomous Agent
`POST /api/v1/agent/run`

Executes multi-step scraping, entity synthesis, and reasoning:

```json
{
  "goal": "Extract pricing tiers and contact emails",
  "target_urls": [
    "https://example.com"
  ],
  "max_steps": 5
}
```

**Response:**
```json
{
  "goal": "Extract pricing tiers and contact emails",
  "status": "completed",
  "steps": [
    {
      "step_number": 1,
      "action": "tool_call:async_scraper",
      "target": "https://example.com",
      "observation": "Successfully extracted 1256 chars. Title: 'Example Domain'"
    },
    {
      "step_number": 2,
      "action": "agent_reasoning:entity_synthesis",
      "target": "https://example.com",
      "observation": "Parsed 3 entity markers matching goal"
    }
  ],
  "structured_output": {
    "query_goal": "Extract pricing tiers and contact emails",
    "sources_analyzed_count": 1,
    "results": [ ... ],
    "status": "success"
  },
  "execution_time_seconds": 0.342
}
```

---

## 🐳 Docker Deployment

```bash
docker build -t agentic-web-scout .
docker run -p 8000:8000 agentic-web-scout
```

---

## 👨‍💻 Author

**Mohd Shahnawaz**
* GitHub: [@MohdShahnawaz7465](https://github.com/MohdShahnawaz7465)
* Focus: Python Backend (FastAPI), Distributed Systems & AI/ML Applications
