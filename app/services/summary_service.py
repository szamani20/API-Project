"""Build the summary user prompt, call OpenAI, and parse the structured report."""
import json
from datetime import datetime

from sqlalchemy.orm import Session

from app.db.models import Repository
from app.models.stats import CommitStats, PullRequestStats
from app.models.summary import SUMMARY_REPORT_SCHEMA, SummaryReport
from app.services.openai_client import OpenAIBundle
from app.services.repo_service import RepoService
from app.services.stats_service import compute_commit_stats, compute_pr_stats


class SummaryService:
    """Orchestrates data fetching and the LLM call for the summary endpoint."""

    def __init__(
        self,
        repo_service: RepoService,
        openai_bundle: OpenAIBundle,
        system_prompt: str,
    ) -> None:
        """Store collaborators and the pre-loaded system prompt text."""
        self._repos = repo_service
        self._openai = openai_bundle
        self._system_prompt = system_prompt

    def generate(self, session: Session, owner: str, name: str) -> SummaryReport:
        """Fetch cached data, render the user prompt, and return the parsed report."""
        repo, commits = self._repos.get_commits(session, owner, name)
        _, prs = self._repos.get_pull_requests(session, owner, name)
        user_prompt = self._build_user_prompt(
            repo, compute_commit_stats(commits), compute_pr_stats(prs)
        )
        return self._invoke_llm(user_prompt)

    def _build_user_prompt(
        self,
        repo: Repository,
        commit_stats: CommitStats,
        pr_stats: PullRequestStats,
    ) -> str:
        """Render the repo metadata and aggregate metrics into a single user prompt."""
        payload = {
            "repository": {
                "owner": repo.owner,
                "name": repo.name,
                "description": repo.description,
                "language": repo.language,
                "created_at": _iso(repo.created_at),
                "updated_at": _iso(repo.updated_at),
                "stargazers_count": repo.stargazers_count,
                "watchers_count": repo.watchers_count,
                "forks_count": repo.forks_count,
                "open_issues_count": repo.open_issues_count,
                "size_kb": repo.size,
                "archived": repo.archived,
                "license_name": repo.license_name,
            },
            "commit_stats": commit_stats.model_dump(mode="json"),
            "pull_request_stats": pr_stats.model_dump(mode="json"),
        }
        return (
            "Analyse the following repository data and produce a summary report "
            "in the exact JSON shape required by the response format. The numbers "
            "below were sampled from the most recent activity window cached "
            "locally.\n\n"
            f"```json\n{json.dumps(payload, indent=2)}\n```"
        )

    def _invoke_llm(self, user_prompt: str) -> SummaryReport:
        """Call the Responses API with a strict JSON schema and parse the output."""
        response = self._openai.client.responses.create(
            model=self._openai.summary_model,
            instructions=self._system_prompt,
            input=user_prompt,
            text={
                "format": {
                    "type": "json_schema",
                    "name": "SummaryReport",
                    "schema": SUMMARY_REPORT_SCHEMA,
                    "strict": True,
                }
            },
        )
        return SummaryReport.model_validate_json(response.output_text)


def _iso(value: datetime | None) -> str | None:
    """Render a datetime as ISO-8601, or pass through None."""
    return value.isoformat() if value else None