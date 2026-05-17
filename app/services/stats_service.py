"""Pure aggregation functions for commit and pull request metrics."""
from collections import Counter
from datetime import datetime, timedelta, timezone

from app.db.models import Commit, PullRequest
from app.models.stats import AuthorActivity, CommitStats, PullRequestStats


def _utcnow() -> datetime:
    """Return naive UTC now so comparisons match stored naive timestamps."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def compute_commit_stats(commits: list[Commit]) -> CommitStats:
    """Compute aggregate commit metrics over the supplied commit list."""
    now = _utcnow()
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)
    recent_authors = [
        c.author_login for c in commits
        if c.author_date >= month_ago and c.author_login
    ]
    top: AuthorActivity | None = None
    if recent_authors:
        login, count = Counter(recent_authors).most_common(1)[0]
        top = AuthorActivity(login=login, commits=count)
    return CommitStats(
        total=len(commits),
        last_commit_at=max((c.author_date for c in commits), default=None),
        in_last_7_days=sum(1 for c in commits if c.author_date >= week_ago),
        in_last_30_days=sum(1 for c in commits if c.author_date >= month_ago),
        unique_authors=len({c.author_login for c in commits if c.author_login}),
        top_author_last_30_days=top,
    )


def compute_pr_stats(prs: list[PullRequest]) -> PullRequestStats:
    """Compute aggregate pull request metrics over the supplied PR list."""
    now = _utcnow()
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)
    merged = [p for p in prs if p.merged_at is not None]
    durations_h = [
        (p.merged_at - p.created_at).total_seconds() / 3600 for p in merged
    ]
    return PullRequestStats(
        total=len(prs),
        open=sum(1 for p in prs if p.state == "open"),
        closed=sum(1 for p in prs if p.state == "closed" and p.merged_at is None),
        merged=len(merged),
        last_merged_at=max((p.merged_at for p in merged), default=None),
        merged_in_last_30_days=sum(1 for p in merged if p.merged_at >= month_ago),
        opened_in_last_7_days=sum(1 for p in prs if p.created_at >= week_ago),
        avg_hours_to_merge=(
            sum(durations_h) / len(durations_h) if durations_h else None
        ),
    )