"""FastAPI application instance and lifecycle wiring."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import openai
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from openai import OpenAI

from app.config import get_settings
from app.db.session import init_db
from app.routers import health, insights, repositories
from app.services.github_client import GitHubClient
from app.services.openai_client import OpenAIBundle
from app.services.repo_service import RepoService
from app.services.summary_service import SummaryService
from app.services.tool_call_service import ToolCallService

_ROOT = Path(__file__).resolve().parents[1]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialise shared resources on startup and release them on shutdown."""
    settings = get_settings()
    app.state.settings = settings
    init_db()

    github_client = GitHubClient(
        base_url=settings.github.base_url,
        api_key=settings.github_api_key,
        per_page=settings.github.per_page,
        max_pages=settings.github.max_pages,
    )
    app.state.github_client = github_client
    repo_service = RepoService(
        client=github_client,
        ttl_seconds=settings.github.freshness_ttl_seconds,
    )
    app.state.repo_service = repo_service

    openai_bundle = OpenAIBundle(
        client=OpenAI(api_key=settings.openai_api_key),
        summary_model=settings.openai.summary_model,
        tool_call_model=settings.openai.tool_call_model,
    )
    app.state.openai_bundle = openai_bundle

    summary_prompt = (_ROOT / settings.openai.summary_system_prompt_path).read_text()
    tool_call_prompt = (_ROOT / settings.openai.tool_call_system_prompt_path).read_text()

    app.state.summary_service = SummaryService(
        repo_service=repo_service,
        openai_bundle=openai_bundle,
        system_prompt=summary_prompt,
    )
    app.state.tool_call_service = ToolCallService(
        repo_service=repo_service,
        openai_bundle=openai_bundle,
        system_prompt=tool_call_prompt,
    )

    try:
        yield
    finally:
        github_client.close()


app = FastAPI(title="GitHub Repo Insights API", lifespan=lifespan)
app.include_router(health.router)
app.include_router(repositories.router)
app.include_router(insights.router)


@app.exception_handler(httpx.HTTPStatusError)
async def _github_http_error(
    request: Request, exc: httpx.HTTPStatusError
) -> JSONResponse:
    """Translate upstream GitHub HTTP errors into informative client responses."""
    status = exc.response.status_code
    if status == 404:
        return JSONResponse(
            status_code=404,
            content={
                "detail": (
                    "Repository not found or inaccessible "
                    "(it may be private, renamed, or removed)."
                )
            },
        )
    if status in (401, 403):
        return JSONResponse(
            status_code=502,
            content={
                "detail": (
                    f"GitHub rejected the request (status {status}); "
                    "check the API key or rate limit."
                )
            },
        )
    return JSONResponse(
        status_code=502,
        content={"detail": f"Upstream GitHub error (status {status})."},
    )


@app.exception_handler(httpx.RequestError)
async def _github_connection_error(
    request: Request, exc: httpx.RequestError
) -> JSONResponse:
    """Translate network-level GitHub failures into a 503."""
    return JSONResponse(
        status_code=503,
        content={"detail": "Could not reach GitHub; try again shortly."},
    )


@app.exception_handler(openai.OpenAIError)
async def _openai_error(
    request: Request, exc: openai.OpenAIError
) -> JSONResponse:
    """Translate OpenAI SDK errors into informative client responses."""
    if isinstance(exc, openai.AuthenticationError):
        return JSONResponse(
            status_code=502,
            content={"detail": "OpenAI authentication failed; check the API key."},
        )
    if isinstance(exc, openai.RateLimitError):
        return JSONResponse(
            status_code=502,
            content={
                "detail": (
                    "OpenAI rate limit or quota reached; try again later or "
                    "check billing."
                )
            },
        )
    if isinstance(exc, (openai.APIConnectionError, openai.APITimeoutError)):
        return JSONResponse(
            status_code=503,
            content={"detail": "Could not reach OpenAI; try again shortly."},
        )
    return JSONResponse(
        status_code=502,
        content={"detail": f"Upstream OpenAI error: {type(exc).__name__}."},
    )