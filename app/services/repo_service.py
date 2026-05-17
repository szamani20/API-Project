"""Orchestrates GitHub fetches, DB persistence, and freshness checks."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import Commit, PullRequest, Repository
from app.services.github_client import GitHubClient


def _parse_dt(value: str | None) -> datetime | None:
    """Parse a GitHub ISO-8601 timestamp into a naive-UTC datetime, or None."""
    if value is None:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)


def _utcnow() -> datetime:
    """Return the current UTC time as a naive datetime (matches stored values)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _is_fresh(timestamp: datetime | None, ttl_seconds: int) -> bool:
    """Return True iff `timestamp` is within `ttl_seconds` of now."""
    if timestamp is None:
        return False
    return _utcnow() - timestamp < timedelta(seconds=ttl_seconds)


class RepoService:
    """Cached access layer over the GitHub client and local SQLite store."""

    def __init__(self, client: GitHubClient, ttl_seconds: int) -> None:
        """Wire the GitHub client and the freshness TTL used for cache checks."""
        self._client = client
        self._ttl = ttl_seconds

    def get_repository(
            self, session: Session, owner: str, name: str
    ) -> Repository:
        """Return the cached Repository, refetching if absent or stale."""
        repo = self._lookup(session, owner, name)
        if repo and _is_fresh(repo.last_updated_at, self._ttl):
            return repo
        return self._sync_repository(session, owner, name, existing=repo)

    def get_commits(
            self, session: Session, owner: str, name: str
    ) -> tuple[Repository, list[Commit]]:
        """Return the repo and its cached commits, refetching commits if stale."""
        repo = self.get_repository(session, owner, name)
        if not _is_fresh(repo.commits_synced_at, self._ttl):
            self._sync_commits(session, repo)
        commits = session.execute(
            select(Commit).where(Commit.repository_id == repo.id)
        ).scalars().all()
        return repo, list(commits)

    def get_pull_requests(
            self, session: Session, owner: str, name: str
    ) -> tuple[Repository, list[PullRequest]]:
        """Return the repo and its cached PRs, refetching PRs if stale."""
        repo = self.get_repository(session, owner, name)
        if not _is_fresh(repo.pulls_synced_at, self._ttl):
            self._sync_pull_requests(session, repo)
        pulls = session.execute(
            select(PullRequest).where(PullRequest.repository_id == repo.id)
        ).scalars().all()
        return repo, list(pulls)

    def _lookup(
            self, session: Session, owner: str, name: str
    ) -> Repository | None:
        """Find a Repository row by (owner, name) or return None."""
        stmt = select(Repository).where(
            Repository.owner == owner, Repository.name == name
        )
        return session.execute(stmt).scalar_one_or_none()

    def _sync_repository(
            self,
            session: Session,
            owner: str,
            name: str,
            existing: Repository | None,
    ) -> Repository:
        """Fetch repo metadata from GitHub and upsert it into the DB."""
        data = self._client.get_repository(owner, name)
        if existing is None:
            repo = Repository(id=data["id"], owner=owner, name=name)
            session.add(repo)
        else:
            repo = existing
        repo.html_url = data["html_url"]
        repo.description = data.get("description")
        repo.created_at = _parse_dt(data["created_at"])
        repo.updated_at = _parse_dt(data["updated_at"])
        repo.size = data["size"]
        repo.stargazers_count = data["stargazers_count"]
        repo.watchers_count = data["watchers_count"]
        repo.forks_count = data["forks_count"]
        repo.open_issues_count = data["open_issues_count"]
        repo.language = data.get("language")
        repo.archived = data["archived"]
        repo.license_name = (data.get("license") or {}).get("name")
        repo.last_updated_at = _utcnow()
        session.commit()
        session.refresh(repo)
        return repo

    def _sync_commits(self, session: Session, repo: Repository) -> None:
        """Replace the repo's cached commits with a fresh page from GitHub."""
        raw = self._client.list_commits(repo.owner, repo.name)
        session.execute(delete(Commit).where(Commit.repository_id == repo.id))
        for item in raw:
            author = item.get("author") or {}
            commit_info = item["commit"]
            session.add(
                Commit(
                    repository_id=repo.id,
                    sha=item["sha"],
                    author_id=author.get("id"),
                    author_login=author.get("login"),
                    message=commit_info["message"],
                    author_date=_parse_dt(commit_info["author"]["date"]),
                    parent_shas=[p["sha"] for p in item.get("parents", [])],
                )
            )
        repo.commits_synced_at = _utcnow()
        session.commit()

    def _sync_pull_requests(self, session: Session, repo: Repository) -> None:
        """Replace the repo's cached PRs with a fresh page from GitHub."""
        raw = self._client.list_pull_requests(repo.owner, repo.name)
        session.execute(
            delete(PullRequest).where(PullRequest.repository_id == repo.id)
        )
        for item in raw:
            user = item.get("user") or {}
            session.add(
                PullRequest(
                    id=item["id"],
                    repository_id=repo.id,
                    number=item["number"],
                    title=item["title"],
                    state=item["state"],
                    created_at=_parse_dt(item["created_at"]),
                    merged_at=_parse_dt(item.get("merged_at")),
                    closed_at=_parse_dt(item.get("closed_at")),
                    user_id=user.get("id"),
                    user_login=user.get("login"),
                    base_sha=item["base"]["sha"],
                    head_sha=item["head"]["sha"],
                    body=item.get("body"),
                )
            )
        repo.pulls_synced_at = _utcnow()
        session.commit()
