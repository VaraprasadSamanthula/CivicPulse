"""SQLAlchemy engine, session factory, FastAPI dependency, and readiness checks."""

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings


class DatabaseNotConfiguredError(RuntimeError):
    """Raised when a database operation is attempted without DATABASE_URL configured."""


@dataclass(frozen=True)
class DatabaseReadinessResult:
    """Safe summary of database and PostGIS readiness without leaking secrets."""

    ready: bool
    database: str
    schema: str
    postgis: str
    detail: str


_engine: Engine | None = None
_engine_url: str | None = None
_session_factory: sessionmaker[Session] | None = None


def build_connect_args(settings: Settings, database_url: str) -> dict[str, Any]:
    """Build Psycopg 3 connection arguments including TLS and connect timeout."""
    connect_args: dict[str, Any] = {
        "connect_timeout": settings.DATABASE_CONNECT_TIMEOUT,
    }
    query_params = parse_qs(urlsplit(database_url).query)
    if "sslmode" not in query_params and settings.DATABASE_SSL_MODE:
        connect_args["sslmode"] = settings.DATABASE_SSL_MODE
    if "sslrootcert" not in query_params and settings.DATABASE_SSL_ROOT_CERT:
        connect_args["sslrootcert"] = settings.DATABASE_SSL_ROOT_CERT
    return connect_args


def create_db_engine(
    settings: Settings,
    *,
    database_url: str | None = None,
) -> Engine:
    """Create a configured synchronous SQLAlchemy Engine with conservative pooling."""
    target_url = database_url or settings.DATABASE_URL
    if not target_url:
        raise DatabaseNotConfiguredError(
            "DATABASE_URL is not configured. Set it in backend/.env before accessing the database."
        )

    engine = create_engine(
        target_url,
        connect_args=build_connect_args(settings, target_url),
        pool_size=settings.DATABASE_POOL_SIZE,
        max_overflow=settings.DATABASE_MAX_OVERFLOW,
        pool_timeout=settings.DATABASE_POOL_TIMEOUT,
        pool_recycle=settings.DATABASE_POOL_RECYCLE,
        pool_pre_ping=settings.DATABASE_POOL_PRE_PING,
    )

    search_path = f"{settings.DATABASE_SCHEMA}, {settings.POSTGIS_SCHEMA}, public"

    @event.listens_for(engine, "connect")
    def _configure_search_path(dbapi_connection: Any, _connection_record: Any) -> None:
        with dbapi_connection.cursor() as cursor:
            cursor.execute(f"SET search_path TO {search_path}")
        if not getattr(dbapi_connection, "autocommit", False):
            dbapi_connection.commit()

    return engine


def get_engine(settings: Settings | None = None) -> Engine:
    """Return a lazily initialized singleton SQLAlchemy Engine."""
    global _engine, _engine_url, _session_factory
    app_settings = settings or get_settings()
    target_url = app_settings.DATABASE_URL
    if not target_url:
        raise DatabaseNotConfiguredError(
            "DATABASE_URL is not configured. Set it in backend/.env before accessing the database."
        )

    if _engine is None or _engine_url != target_url:
        if _engine is not None:
            _engine.dispose()
        _engine = create_db_engine(app_settings, database_url=target_url)
        _engine_url = target_url
        _session_factory = sessionmaker(
            bind=_engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _engine


def get_session_factory(settings: Settings | None = None) -> sessionmaker[Session]:
    """Return the lazily initialized SQLAlchemy sessionmaker."""
    get_engine(settings)
    assert _session_factory is not None
    return _session_factory


def reset_db_engine() -> None:
    """Dispose the cached engine and session factory (useful for tests)."""
    global _engine, _engine_url, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _engine_url = None
    _session_factory = None


@contextmanager
def session_scope(settings: Settings | None = None) -> Generator[Session, None, None]:
    """Context manager providing transactional session commit/rollback/close lifecycle."""
    factory = get_session_factory(settings)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLAlchemy Session with automatic cleanup."""
    factory = get_session_factory()
    db = factory()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_readiness(settings: Settings | None = None) -> DatabaseReadinessResult:
    """Perform a lightweight database, schema, migration, and PostGIS readiness check."""
    app_settings = settings or get_settings()
    schema_name = app_settings.DATABASE_SCHEMA

    if not app_settings.DATABASE_URL:
        return DatabaseReadinessResult(
            ready=False,
            database="unconfigured",
            schema="uninitialized",
            postgis="unknown",
            detail="Database connection is not configured.",
        )

    try:
        engine = get_engine(app_settings)
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

            schema_exists = bool(
                connection.execute(
                    text(
                        "SELECT EXISTS ("
                        "SELECT 1 FROM information_schema.schemata WHERE schema_name = :schema_name"
                        ")"
                    ),
                    {"schema_name": schema_name},
                ).scalar()
            )
            if not schema_exists:
                return DatabaseReadinessResult(
                    ready=False,
                    database="connected",
                    schema="missing",
                    postgis="unknown",
                    detail="Application database schema is not initialized.",
                )

            postgis_version = connection.execute(
                text("SELECT extversion FROM pg_extension WHERE extname = 'postgis'")
            ).scalar()
            if not postgis_version:
                return DatabaseReadinessResult(
                    ready=False,
                    database="connected",
                    schema="initialized",
                    postgis="missing",
                    detail="PostGIS extension is not enabled.",
                )

            alembic_table_exists = bool(
                connection.execute(
                    text("SELECT to_regclass(:table_name) IS NOT NULL"),
                    {"table_name": f"{schema_name}.alembic_version"},
                ).scalar()
            )
            if not alembic_table_exists:
                return DatabaseReadinessResult(
                    ready=False,
                    database="connected",
                    schema="unmigrated",
                    postgis="available",
                    detail="Database migrations have not been applied.",
                )

        return DatabaseReadinessResult(
            ready=True,
            database="connected",
            schema="initialized",
            postgis="available",
            detail="Database, schema migrations, and PostGIS are ready.",
        )
    except SQLAlchemyError:
        return DatabaseReadinessResult(
            ready=False,
            database="unavailable",
            schema="unknown",
            postgis="unknown",
            detail="Unable to connect to the database service.",
        )
