"""Health check endpoint for verifying backend service availability."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.config import get_settings

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Response schema for backend service availability checks."""

    name: str = Field(..., description="Application name.", examples=["CivicPulse"])
    status: Literal["healthy"] = Field(
        ...,
        description="Operational status of the backend API process.",
        examples=["healthy"],
    )
    version: str = Field(..., description="Current API semantic version.", examples=["0.1.0"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check backend service health",
    description=(
        "Returns the operational status and version of the CivicPulse backend API. "
        "This endpoint verifies backend process availability only."
    ),
)
def read_health() -> HealthResponse:
    """Return backend availability metadata."""
    settings = get_settings()
    return HealthResponse(
        name=settings.APP_NAME,
        status="healthy",
        version=settings.APP_VERSION,
    )
