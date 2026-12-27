"""Offline unit tests for Phase 2 database configuration, ORM metadata, and readiness API."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from geoalchemy2 import Geography

from app.core.config import Settings, mask_database_url
from app.db.base import CIVICPULSE_SCHEMA
from app.db.session import (
    DatabaseNotConfiguredError,
    DatabaseReadinessResult,
    build_connect_args,
    check_database_readiness,
    create_db_engine,
    get_db,
    session_scope,
)
from app.main import app
from app.models import Base

BACKEND_DIR = Path(__file__).resolve().parents[1]


def test_database_settings_normalization_and_masking() -> None:
    """PostgreSQL URLs normalize to psycopg3 and passwords are redacted by mask_database_url."""
    settings = Settings(
        DATABASE_URL="postgres://civic_user:super-secret@db.example.com:5432/postgres"
    )
    assert settings.DATABASE_URL == (
        "postgresql+psycopg://civic_user:super-secret@db.example.com:5432/postgres"
    )
    assert settings.DATABASE_SCHEMA == "civicpulse"
    assert settings.POSTGIS_SCHEMA == "extensions"
    assert settings.DATABASE_POOL_SIZE == 5
    assert settings.DATABASE_SSL_MODE == "require"
    assert "super-secret" not in repr(settings)
    assert (
        mask_database_url(settings.DATABASE_URL)
        == "postgresql+psycopg://civic_user:***@db.example.com:5432/postgres"
    )

    with pytest.raises(ValueError, match="PostgreSQL connection string"):
        Settings(DATABASE_URL="sqlite:///./local.db")

    with pytest.raises(ValueError, match="Invalid PostgreSQL schema identifier"):
        Settings(DATABASE_SCHEMA="civicpulse; DROP SCHEMA public;")


def test_database_engine_configuration_and_missing_url_behavior() -> None:
    """Engine creation fails cleanly without DATABASE_URL and configures TLS/pool with it."""
    unconfigured = Settings(DATABASE_URL=None)
    with pytest.raises(DatabaseNotConfiguredError):
        create_db_engine(unconfigured)

    configured = Settings(
        DATABASE_URL="postgresql://user:pass@pooler.supabase.com:5432/postgres",
        DATABASE_CONNECT_TIMEOUT=15,
        DATABASE_SSL_MODE="verify-full",
        DATABASE_SSL_ROOT_CERT="/etc/ssl/supabase-ca.crt",
        DATABASE_POOL_SIZE=4,
        DATABASE_MAX_OVERFLOW=2,
    )
    connect_args = build_connect_args(configured, configured.DATABASE_URL or "")
    assert connect_args == {
        "connect_timeout": 15,
        "sslmode": "verify-full",
        "sslrootcert": "/etc/ssl/supabase-ca.crt",
    }

    engine = create_db_engine(configured)
    try:
        assert engine.dialect.name == "postgresql"
        assert engine.dialect.driver == "psycopg"
        assert engine.pool.size() == 4
    finally:
        engine.dispose()


def test_session_scope_and_get_db_lifecycle(monkeypatch: pytest.MonkeyPatch) -> None:
    """session_scope and get_db commit/rollback and always close sessions cleanly."""
    events: list[str] = []

    class FakeSession:
        def commit(self) -> None:
            events.append("commit")

        def rollback(self) -> None:
            events.append("rollback")

        def close(self) -> None:
            events.append("close")

    monkeypatch.setattr("app.db.session.get_session_factory", lambda _s=None: FakeSession)

    with session_scope(Settings(DATABASE_URL=None)) as session:
        assert isinstance(session, FakeSession)
    assert events == ["commit", "close"]

    events.clear()
    with pytest.raises(RuntimeError, match="boom"):
        with session_scope(Settings(DATABASE_URL=None)):
            raise RuntimeError("boom")
    assert events == ["rollback", "close"]

    events.clear()
    gen = get_db()
    db_session = next(gen)
    assert isinstance(db_session, FakeSession)
    with pytest.raises(RuntimeError, match="route error"):
        gen.throw(RuntimeError("route error"))
    assert events == ["rollback", "close"]


def test_orm_metadata_tables_constraints_and_spatial_indexes() -> None:
    """All nine CivicPulse tables, PostGIS point column, and key indexes are defined."""
    expected_tables = {
        f"{CIVICPULSE_SCHEMA}.departments",
        f"{CIVICPULSE_SCHEMA}.categories",
        f"{CIVICPULSE_SCHEMA}.users",
        f"{CIVICPULSE_SCHEMA}.sessions",
        f"{CIVICPULSE_SCHEMA}.complaints",
        f"{CIVICPULSE_SCHEMA}.complaint_images",
        f"{CIVICPULSE_SCHEMA}.assignments",
        f"{CIVICPULSE_SCHEMA}.status_history",
        f"{CIVICPULSE_SCHEMA}.notifications",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))

    complaints_table = Base.metadata.tables[f"{CIVICPULSE_SCHEMA}.complaints"]
    location_type = complaints_table.c.location.type
    assert isinstance(location_type, Geography)
    assert location_type.geometry_type == "POINT"
    assert location_type.srid == 4326

    complaint_index_names = {idx.name for idx in complaints_table.indexes}
    assert "ix_complaints_location_gist" in complaint_index_names
    assert "ix_complaints_status_category" in complaint_index_names

    assignments_table = Base.metadata.tables[f"{CIVICPULSE_SCHEMA}.assignments"]
    assignment_indexes = {idx.name: idx for idx in assignments_table.indexes}
    assert "uq_assignments_one_active_per_complaint" in assignment_indexes
    assert assignment_indexes["uq_assignments_one_active_per_complaint"].unique is True


def test_readiness_check_and_endpoint_responses(monkeypatch: pytest.MonkeyPatch) -> None:
    """GET /api/ready returns 503 when unconfigured/unavailable and 200 when ready."""
    client = TestClient(app)

    unconfigured = Settings(DATABASE_URL=None)
    monkeypatch.setattr("app.api.routes.readiness.get_settings", lambda: unconfigured)
    res_unconfigured = client.get("/api/ready")
    assert res_unconfigured.status_code == 503
    assert res_unconfigured.json() == {
        "status": "unavailable",
        "database": "unconfigured",
        "schema": "uninitialized",
        "postgis": "unknown",
        "detail": "Database connection is not configured.",
    }

    monkeypatch.setattr(
        "app.api.routes.readiness.check_database_readiness",
        lambda _settings: DatabaseReadinessResult(
            ready=True,
            database="connected",
            schema="initialized",
            postgis="available",
            detail="Database, schema migrations, and PostGIS are ready.",
        ),
    )
    res_ready = client.get("/api/ready")
    assert res_ready.status_code == 200
    assert res_ready.json()["status"] == "ready"
    assert res_ready.json()["postgis"] == "available"

    # Verify check_database_readiness handles missing URL cleanly
    direct_result = check_database_readiness(Settings(DATABASE_URL=None))
    assert direct_result.ready is False
    assert direct_result.database == "unconfigured"


def test_alembic_offline_sql_generation(capsys: pytest.CaptureFixture[str]) -> None:
    """Alembic offline SQL generation emits civicpulse schema, PostGIS, and all tables."""
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))

    command.upgrade(alembic_cfg, "head", sql=True)
    generated_sql = capsys.readouterr().out

    assert "CREATE SCHEMA IF NOT EXISTS civicpulse" in generated_sql
    assert "CREATE EXTENSION IF NOT EXISTS postgis WITH SCHEMA extensions" in generated_sql
    assert "CREATE TABLE civicpulse.complaints" in generated_sql
    assert "location geography(POINT,4326) NOT NULL" in generated_sql
    assert "ix_complaints_location_gist" in generated_sql
    assert "uq_assignments_one_active_per_complaint" in generated_sql
    assert "CREATE TABLE civicpulse.status_history" in generated_sql
    assert isinstance(SimpleNamespace(sql=generated_sql), SimpleNamespace)
