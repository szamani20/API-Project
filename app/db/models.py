"""SQLAlchemy ORM models for cached GitHub data."""
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base shared by all ORM models."""


class Repository(Base):
    """Cached repository metadata plus per-collection sync timestamps."""

    __tablename__ = "repositories"
    __table_args__ = (
        Index("ix_repositories_owner_name", "owner", "name", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner: Mapped[str] = mapped_column(String)
    name: Mapped[str] = mapped_column(String)
    html_url: Mapped[str] = mapped_column(String)
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
    size: Mapped[int] = mapped_column(Integer)
    stargazers_count: Mapped[int] = mapped_column(Integer)
    watchers_count: Mapped[int] = mapped_column(Integer)
    forks_count: Mapped[int] = mapped_column(Integer)
    open_issues_count: Mapped[int] = mapped_column(Integer)
    language: Mapped[str | None] = mapped_column(String)
    archived: Mapped[bool] = mapped_column(Boolean)
    license_name: Mapped[str | None] = mapped_column(String)
    last_updated_at: Mapped[datetime] = mapped_column(DateTime)
    commits_synced_at: Mapped[datetime | None] = mapped_column(DateTime)
    pulls_synced_at: Mapped[datetime | None] = mapped_column(DateTime)


class Commit(Base):
    """A single commit cached under its parent repository."""

    __tablename__ = "commits"

    repository_id: Mapped[int] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"), primary_key=True
    )
    sha: Mapped[str] = mapped_column(String, primary_key=True)
    author_id: Mapped[int | None] = mapped_column(Integer)
    author_login: Mapped[str | None] = mapped_column(String)
    message: Mapped[str] = mapped_column(Text)
    author_date: Mapped[datetime] = mapped_column(DateTime)
    parent_shas: Mapped[list[str]] = mapped_column(JSON)


class PullRequest(Base):
    """A single pull request cached under its parent repository."""

    __tablename__ = "pull_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    merged_at: Mapped[datetime | None] = mapped_column(DateTime)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    user_id: Mapped[int | None] = mapped_column(Integer)
    user_login: Mapped[str | None] = mapped_column(String)
    base_sha: Mapped[str] = mapped_column(String)
    head_sha: Mapped[str] = mapped_column(String)
    body: Mapped[str | None] = mapped_column(Text)
