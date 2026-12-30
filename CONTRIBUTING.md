# Contributing to Agentic Web Scout

Thanks for contributing! Keep changes focused, offline-testable, and honest about what runs deterministically vs. with future LLM providers.

## Local Setup

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

## Checks Before Opening a PR

```bash
ruff check app api tests
pytest -v --cov=app
node --check app/static/app.js
```

## Standards

- Never commit `.env` files, secrets, or real API keys.
- All tests must run offline using mocked `httpx` transports/fakes.
- Preserve SSRF checks on every URL and redirect hop.
- Use conventional commit prefixes (`feat:`, `fix:`, `security:`, `test:`, `docs:`, `style:`, `build:`, `ci:`).
