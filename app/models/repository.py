"""Pydantic models for the repository basic-info endpoint."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class RepositoryResponse(BaseModel):
    """Cached basic metadata for a single repository."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    owner: str
    name: str
    html_url: str
    description: str | None
    created_at: datetime
    updated_at: datetime
    size: int
    stargazers_count: int
    watchers_count: int
    forks_count: int
    open_issues_count: int
    language: str | None
    archived: bool
    license_name: str | None
    last_updated_at: datetime