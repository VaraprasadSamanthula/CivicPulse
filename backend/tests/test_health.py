"""Automated tests for the CivicPulse health endpoint and application metadata."""

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app

client = TestClient(app)


def test_health_endpoint_returns_expected_payload() -> None:
    """GET /api/health returns HTTP 200 and matches the HealthResponse schema."""
    settings = get_settings()
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "name": settings.APP_NAME,
        "status": "healthy",
        "version": settings.APP_VERSION,
    }


def test_swagger_docs_and_openapi_schema_are_available() -> None:
    """Swagger UI and OpenAPI JSON are exposed with configured CivicPulse metadata."""
    docs_response = client.get("/docs")
    openapi_response = client.get("/openapi.json")

    assert docs_response.status_code == 200
    assert openapi_response.status_code == 200

    schema = openapi_response.json()
    assert schema["info"]["title"] == "CivicPulse"
    assert schema["info"]["version"] == "0.1.0"
    assert "/api/health" in schema["paths"]
