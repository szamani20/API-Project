"""Pydantic models for the health endpoint."""
from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Response payload for GET /health."""

    status: str
