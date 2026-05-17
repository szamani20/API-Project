"""Pydantic models for the repository stats endpoint."""
from datetime import datetime

from pydantic import BaseModel


class AuthorActivity(BaseModel):
    """A GitHub login paired with a commit count over a window."""

    login: str
    commits: int


class CommitStats(BaseModel):
    """Aggregate metrics computed over the cached commits for a repository."""

    total: int
    last_commit_at: datetime | None
    in_last_7_days: int
    in_last_30_days: int
    unique_authors: int
    top_author_last_30_days: AuthorActivity | None


class PullRequestStats(BaseModel):
    """Aggregate metrics computed over the cached pull requests for a repository.

    `closed` counts PRs closed without being merged; `merged` counts PRs with a
    `merged_at` timestamp. `avg_hours_to_merge` is the mean of
    (merged_at - created_at) across merged PRs, in hours.
    """

    total: int
    open: int
    closed: int
    merged: int
    last_merged_at: datetime | None
    merged_in_last_30_days: int
    opened_in_last_7_days: int
    avg_hours_to_merge: float | None


class RepositoryStatsResponse(BaseModel):
    """Combined commit and PR stats for a repository."""

    owner: str
    name: str
    commits: CommitStats
    pull_requests: PullRequestStats