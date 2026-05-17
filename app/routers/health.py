"""Health check router."""
from fastapi import APIRouter

from app.models.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return a simple liveness signal so callers can verify the API is up."""
    return HealthResponse(status="ok")
