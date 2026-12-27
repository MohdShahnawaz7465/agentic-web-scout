import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from app.api.routes import router
from app.core.config import settings

STATIC_INDEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "index.html")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Asynchronous web agent and structured data extraction engine powered by FastAPI.",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix=settings.API_V1_PREFIX)


def _read_demo_html() -> str:
    with open(STATIC_INDEX, encoding="utf-8") as f:
        return f.read()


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
            "demo": "/demo",
            "documentation": "/docs",
            "health": f"{settings.API_V1_PREFIX}/health",
        }
    )
