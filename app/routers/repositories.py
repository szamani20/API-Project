"""Endpoints exposing cached repository metadata and aggregate stats."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.deps import get_repo_service
from app.models.repository import RepositoryResponse
from app.models.stats import RepositoryStatsResponse
from app.services.repo_service import RepoService
from app.services.stats_service import compute_commit_stats, compute_pr_stats

router = APIRouter(prefix="/repos", tags=["repositories"])


@router.get("/{owner}/{name}", response_model=RepositoryResponse)
def get_repository(
    owner: str,
    name: str,
    session: Session = Depends(get_session),
    service: RepoService = Depends(get_repo_service),
) -> RepositoryResponse:
    """Return cached basic info for `owner/name`, refreshing from GitHub if stale."""
    repo = service.get_repository(session, owner, name)
    return RepositoryResponse.model_validate(repo)


@router.get("/{owner}/{name}/stats", response_model=RepositoryStatsResponse)
def get_repository_stats(
    owner: str,
    name: str,
    session: Session = Depends(get_session),
    service: RepoService = Depends(get_repo_service),
) -> RepositoryStatsResponse:
    """Return aggregate commit and PR stats for `owner/name`, refreshing as needed."""
    _, commits = service.get_commits(session, owner, name)
    _, prs = service.get_pull_requests(session, owner, name)
    return RepositoryStatsResponse(
        owner=owner,
        name=name,
        commits=compute_commit_stats(commits),
        pull_requests=compute_pr_stats(prs),
    )