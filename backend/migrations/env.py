"""Alembic migration environment for CivicPulse."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import text

from app.core.config import get_settings
from app.db.base import CIVICPULSE_SCHEMA
from app.db.session import create_db_engine
from app.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def include_object(
    _object: object,
    _name: str | None,
    type_: str,
    _reflected: bool,
    compare_to: object,
) -> bool:
    """Restrict Alembic autogenerate and inspection strictly to the CivicPulse schema."""
    if type_ == "table":
        schema = getattr(_object, "schema", None)
        if schema != CIVICPULSE_SCHEMA:
            return False
    if compare_to is not None:
        compare_schema = getattr(compare_to, "schema", None)
        if compare_schema is not None and compare_schema != CIVICPULSE_SCHEMA:
            return False
    return True


def run_migrations_offline() -> None:
    """Run migrations in offline SQL-script mode without opening a database connection."""
    settings = get_settings()
    url = settings.get_migration_database_url() or "postgresql+psycopg://localhost/civicpulse"
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_schemas=True,
        include_object=include_object,
        version_table_schema=settings.DATABASE_SCHEMA,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against the configured PostgreSQL database."""
    settings = get_settings()
    migration_url = settings.get_migration_database_url()
    if not migration_url:
        raise RuntimeError(
            "DATABASE_URL (or DATABASE_MIGRATION_URL) must be configured before running migrations."
        )

    connectable = create_db_engine(settings, database_url=migration_url)

    try:
        with connectable.connect() as connection:
            # Ensure the private CivicPulse schema exists before Alembic creates civicpulse.alembic_version.
            connection.execute(
                text(f'CREATE SCHEMA IF NOT EXISTS "{settings.DATABASE_SCHEMA}"')
            )
            connection.commit()

            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                include_schemas=True,
                include_object=include_object,
                version_table_schema=settings.DATABASE_SCHEMA,
            )

            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
