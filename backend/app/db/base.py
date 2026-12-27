"""Shared SQLAlchemy declarative base and schema naming conventions."""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

CIVICPULSE_SCHEMA = "civicpulse"

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Declarative base shared across all CivicPulse ORM models."""

    metadata = MetaData(
        schema=CIVICPULSE_SCHEMA,
        naming_convention=NAMING_CONVENTION,
    )
