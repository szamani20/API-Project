"""Tool definitions exposed to the OpenAI tool-calling endpoint."""
from dataclasses import dataclass
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.db.models import Repository
from app.services.repo_service import RepoService
from app.services.stats_service import compute_commit_stats, compute_pr_stats


@dataclass
class ToolContext:
    """Per-request context: DB session, RepoService, and target owner/name."""

    session: Session
    service: RepoService
    owner: str
    name: str


def _serialize_repository(repo: Repository) -> dict:
    """Render a Repository row as a JSON-safe dict for tool output."""
    return {
        "owner": repo.owner,
        "name": repo.name,
        "description": repo.description,
        "language": repo.language,
        "created_at": repo.created_at.isoformat(),
        "stargazers_count": repo.stargazers_count,
        "watchers_count": repo.watchers_count,
        "forks_count": repo.forks_count,
        "open_issues_count": repo.open_issues_count,
        "size_kb": repo.size,
        "archived": repo.archived,
        "license_name": repo.license_name,
    }


def _tool_get_repository_overview(ctx: ToolContext) -> dict:
    """Return repo metadata together with aggregate commit and PR statistics."""
    repo, commits = ctx.service.get_commits(ctx.session, ctx.owner, ctx.name)
    _, prs = ctx.service.get_pull_requests(ctx.session, ctx.owner, ctx.name)
    return {
        "repository": _serialize_repository(repo),
        "commit_stats": compute_commit_stats(commits).model_dump(mode="json"),
        "pull_request_stats": compute_pr_stats(prs).model_dump(mode="json"),
    }


def _tool_list_commits(
    ctx: ToolContext, limit: int, author_login: str | None
) -> list[dict]:
    """List recent cached commits, newest first, optionally filtered by author."""
    _, commits = ctx.service.get_commits(ctx.session, ctx.owner, ctx.name)
    if author_login:
        commits = [c for c in commits if c.author_login == author_login]
    commits = sorted(commits, key=lambda c: c.author_date, reverse=True)[:limit]
    return [
        {
            "sha": c.sha,
            "author_login": c.author_login,
            "author_date": c.author_date.isoformat(),
            "message": c.message,
        }
        for c in commits
    ]


def _tool_list_pull_requests(
    ctx: ToolContext,
    limit: int,
    state: str | None,
    author_login: str | None,
) -> list[dict]:
    """List recent cached PRs, newest first, optionally filtered by state and author."""
    _, prs = ctx.service.get_pull_requests(ctx.session, ctx.owner, ctx.name)
    if state:
        prs = [p for p in prs if p.state == state]
    if author_login:
        prs = [p for p in prs if p.user_login == author_login]
    prs = sorted(prs, key=lambda p: p.created_at, reverse=True)[:limit]
    return [
        {
            "number": p.number,
            "title": p.title,
            "state": p.state,
            "user_login": p.user_login,
            "created_at": p.created_at.isoformat(),
            "merged_at": p.merged_at.isoformat() if p.merged_at else None,
            "closed_at": p.closed_at.isoformat() if p.closed_at else None,
        }
        for p in prs
    ]


# Registry: tool name -> (callable, Responses-API tool definition).
# Schemas are strict-mode compatible: every property is required, optional
# fields are nullable, additionalProperties is closed.
_TOOLS: dict[str, tuple[Callable[..., Any], dict[str, Any]]] = {
    "get_repository_overview": (
        _tool_get_repository_overview,
        {
            "type": "function",
            "name": "get_repository_overview",
            "description": (
                "Return basic metadata for the repository (description, language, "
                "stars, forks, etc.) along with aggregate commit and pull request "
                "statistics. Best first call for broad questions."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    ),
    "list_commits": (
        _tool_list_commits,
        {
            "type": "function",
            "name": "list_commits",
            "description": (
                "List recent cached commits for the repository, newest first. "
                "Set author_login to filter by author; null means no filter."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Maximum commits to return (1-50).",
                    },
                    "author_login": {
                        "type": ["string", "null"],
                        "description": "Filter by GitHub login, or null for no filter.",
                    },
                },
                "required": ["limit", "author_login"],
                "additionalProperties": False,
            },
        },
    ),
    "list_pull_requests": (
        _tool_list_pull_requests,
        {
            "type": "function",
            "name": "list_pull_requests",
            "description": (
                "List recent cached pull requests for the repository, newest "
                "first. Set state to 'open' or 'closed' (or null for any) and "
                "author_login to filter by PR opener."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Maximum PRs to return (1-50).",
                    },
                    "state": {
                        "type": ["string", "null"],
                        "description": "'open', 'closed', or null for any state.",
                    },
                    "author_login": {
                        "type": ["string", "null"],
                        "description": "Filter by GitHub login, or null for no filter.",
                    },
                },
                "required": ["limit", "state", "author_login"],
                "additionalProperties": False,
            },
        },
    ),
}


def get_openai_tool_definitions() -> list[dict[str, Any]]:
    """Return the list of tool specs in the Responses-API format."""
    return [defn for _, defn in _TOOLS.values()]


def execute_tool(name: str, arguments: dict, ctx: ToolContext) -> Any:
    """Dispatch a tool call by name with the JSON-decoded arguments."""
    if name not in _TOOLS:
        raise ValueError(f"Unknown tool: {name}")
    fn, _ = _TOOLS[name]
    return fn(ctx, **arguments)