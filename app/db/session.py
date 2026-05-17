"""SQLAlchemy engine, session factory, and DB initialisation."""
from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.db.models import Base

_settings = get_settings()

engine = create_engine(
    f"sqlite:///{_settings.database.path}",
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_db() -> None:
    """Create the SQLite parent directory (if missing) and all ORM tables."""
    Path(_settings.database.path).parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    """Yield a SQLAlchemy session and close it after use (FastAPI dependency)."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
