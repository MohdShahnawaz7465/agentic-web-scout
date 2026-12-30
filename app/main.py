"""Agentic Web Scout — FastAPI application entrypoint."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import health_check, router, scraper_service
from app.core.config import configure_logging, settings
from app.core.rate_limit import SlidingWindowRateLimiter

configure_logging()

STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_INDEX = STATIC_DIR / "index.html"

rate_limiter = SlidingWindowRateLimiter(limit_per_minute=settings.RATE_LIMIT_PER_MINUTE)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    await scraper_service.aclose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "Asynchronous web extraction and deterministic structured intelligence API "
        "powered by FastAPI, asyncio, and Pydantic v2."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

allowed_origins = settings.allowed_origins_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials="*" not in allowed_origins,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    if path in (f"{settings.API_V1_PREFIX}/extract", f"{settings.API_V1_PREFIX}/agent/run"):
        client_ip = request.client.host if request.client else "unknown"
        allowed, retry_after = rate_limiter.allow(client_ip)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please slow down."},
                headers={"Retry-After": str(retry_after)},
            )

    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return response


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

app.include_router(router, prefix=settings.API_V1_PREFIX)


def _read_demo_html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


@app.get("/health", tags=["System"])
async def root_health():
    """Root health check alias returning JSON."""
    return await health_check()


@app.get("/demo", response_class=HTMLResponse, include_in_schema=False)
async def demo_ui():
    return HTMLResponse(content=_read_demo_html())


@app.get("/")
async def root(request: Request):
    accept = request.headers.get("accept", "")
    if "text/html" in accept and "application/json" not in accept:
        return HTMLResponse(content=_read_demo_html())
    return JSONResponse(
        {
            "message": f"Welcome to {settings.PROJECT_NAME} v{settings.VERSION}",
            "mode": "deterministic",
            "demo": "/demo",
            "documentation": "/docs",
            "health": f"{settings.API_V1_PREFIX}/health",
        }
    )
