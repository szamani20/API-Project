"""Shared FastAPI dependencies."""
from fastapi import Request

from app.services.repo_service import RepoService
from app.services.summary_service import SummaryService
from app.services.tool_call_service import ToolCallService


def get_repo_service(request: Request) -> RepoService:
    """Return the RepoService stashed on app.state by the lifespan handler."""
    return request.app.state.repo_service


def get_summary_service(request: Request) -> SummaryService:
    """Return the SummaryService stashed on app.state by the lifespan handler."""
    return request.app.state.summary_service


def get_tool_call_service(request: Request) -> ToolCallService:
    """Return the ToolCallService stashed on app.state by the lifespan handler."""
    return request.app.state.tool_call_service