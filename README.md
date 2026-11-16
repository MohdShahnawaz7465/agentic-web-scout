# Agentic Web Scout ⚡🕷️

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python)](https://python.org)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?style=flat-square&logo=pydantic)](https://pydantic.dev)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg?style=flat-square)](LICENSE)

An asynchronous, production-grade autonomous agent and web intelligence engine built with **FastAPI**, **asyncio**, and **Pydantic v2**. Designed to plan multi-step web crawls, bypass anti-scraping noise, extract structured entities (pricing, contacts, domain keywords), and output clean JSON for downstream LLM reasoning.

---

## 🌟 Key Features

- **Asynchronous ReAct Agent Loop**: Executes goal-driven multi-step plans with explicit tool calls (`tool_call:async_scraper`), observations, and entity synthesis steps.
- **Async High-Throughput Scraper**: Built with `httpx` and `BeautifulSoup4` for parallel non-blocking page crawling, HTML sanitization, and structured parsing.
- **Pydantic v2 Validation**: Strict typing and request/response serialization with built-in URL validation.
- **Automated Entity Synthesis**: Intelligent extraction of pricing models, email contacts, and semantic domain keywords.
- **Production-Ready Architecture**: Clean modular layout (`core/`, `api/`, `schemas/`, `services/`), Docker support, and automatic interactive Swagger/OpenAPI docs.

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
* **Interactive Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
* **ReDoc Documentation**: [http://localhost:8000/redoc](http://localhost:8000/redoc)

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
