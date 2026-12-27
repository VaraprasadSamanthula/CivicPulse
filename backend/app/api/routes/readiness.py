"""Database readiness endpoint for verifying PostgreSQL, schema, and PostGIS availability."""

from typing import Literal

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.db.session import check_database_readiness

router = APIRouter(tags=["Health"])


class ReadinessResponse(BaseModel):
    """Safe database readiness status response without leaking credentials or internals."""

    status: Literal["ready", "unavailable"] = Field(
        ...,
        description="Overall database readiness state.",
        examples=["ready"],
    )
    database: str = Field(
        ...,
        description="Database connectivity status.",
        examples=["connected"],
    )
    schema_status: str = Field(
        ...,
        alias="schema",
        description="CivicPulse private schema and migration initialization status.",
        examples=["initialized"],
    )
    postgis: str = Field(
        ...,
        description="PostGIS extension availability.",
        examples=["available"],
    )
    detail: str = Field(
        ...,
        description="Safe human-readable readiness summary.",
        examples=["Database, schema migrations, and PostGIS are ready."],
    )

    model_config = {"populate_by_name": True}


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={
        status.HTTP_200_OK: {"model": ReadinessResponse, "description": "Database is ready."},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ReadinessResponse,
            "description": "Database is unavailable or uninitialized.",
        },
    },
    summary="Check database and PostGIS readiness",
    description=(
        "Verifies live PostgreSQL connectivity, CivicPulse schema initialization, "
        "Alembic migration state, and PostGIS availability without exposing credentials."
    ),
)
def read_readiness() -> JSONResponse:
    """Return HTTP 200 when database and PostGIS are ready, or HTTP 503 otherwise."""
    result = check_database_readiness(get_settings())
    payload = ReadinessResponse(
        status="ready" if result.ready else "unavailable",
        database=result.database,
        schema=result.schema,
        postgis=result.postgis,
        detail=result.detail,
    )
    http_status = status.HTTP_200_OK if result.ready else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=http_status, content=payload.model_dump(by_alias=True))
