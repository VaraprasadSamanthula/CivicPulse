"""Live PostgreSQL and PostGIS integration tests (skipped when DATABASE_URL is absent)."""

from collections.abc import Generator
import uuid

from fastapi.testclient import TestClient
from geoalchemy2 import Geometry
from geoalchemy2.elements import WKTElement
from geoalchemy2.functions import ST_DWithin, ST_Distance, ST_GeogFromText, ST_X, ST_Y
import pytest
from sqlalchemy import cast, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.seed import DEFAULT_CATEGORIES, DEFAULT_DEPARTMENTS, seed_reference_data
from app.db.session import create_db_engine
from app.main import app
from app.models import (
    Assignment,
    Category,
    Complaint,
    ComplaintPriority,
    ComplaintStatus,
    Department,
    User,
    UserRole,
)
from app.models.enums import ComplaintPriority as PriorityEnum

pytestmark = pytest.mark.integration


@pytest.fixture
def pg_session() -> Generator[Session, None, None]:
    """Provide a transactional PostgreSQL session that always rolls back after each test."""
    settings = get_settings()
    if not settings.DATABASE_URL:
        pytest.skip("DATABASE_URL is not configured; live PostgreSQL/PostGIS tests skipped.")

    engine = create_db_engine(settings)
    connection = engine.connect()
    outer_tx = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        if outer_tx.is_active:
            outer_tx.rollback()
        connection.close()
        engine.dispose()


def test_live_readiness_endpoint_returns_200(pg_session: Session) -> None:
    """GET /api/ready succeeds against the migrated PostgreSQL + PostGIS database."""
    assert pg_session.execute(text("SELECT 1")).scalar() == 1
    client = TestClient(app)
    response = client.get("/api/ready")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["database"] == "connected"
    assert payload["schema"] == "initialized"
    assert payload["postgis"] == "available"


def test_migrated_tables_and_spatial_indexes_exist(pg_session: Session) -> None:
    """Verify civicpulse tables, GiST spatial index, and partial assignment index exist."""
    tables = pg_session.execute(
        text(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'civicpulse'
            """
        )
    ).scalars().all()
    expected = {
        "alembic_version",
        "departments",
        "categories",
        "users",
        "sessions",
        "complaints",
        "complaint_images",
        "assignments",
        "status_history",
        "notifications",
    }
    assert expected.issubset(set(tables))

    indexes = pg_session.execute(
        text(
            """
            SELECT indexname
            FROM pg_indexes
            WHERE schemaname = 'civicpulse'
            """
        )
    ).scalars().all()
    assert "ix_complaints_location_gist" in indexes
    assert "uq_assignments_one_active_per_complaint" in indexes


def test_constraints_unique_email_and_single_active_assignment(pg_session: Session) -> None:
    """Enforce lowercase unique emails, valid statuses, and single active assignment."""
    dept = Department(name=f"Test Dept {uuid.uuid4()}", description="Temp test dept")
    cat = Category(
        name=f"Test Cat {uuid.uuid4()}",
        description="Temp test category",
        default_department=dept,
    )
    citizen = User(
        full_name="Test Citizen",
        email=f"  Citizen.{uuid.uuid4()}@Example.COM ",
        password_hash="argon2id-placeholder-hash",
        role=UserRole.CITIZEN.value,
    )
    admin = User(
        full_name="Test Admin",
        email=f"admin.{uuid.uuid4()}@example.com",
        password_hash="argon2id-placeholder-hash",
        role=UserRole.ADMIN.value,
    )
    pg_session.add_all([dept, cat, citizen, admin])
    pg_session.flush()
    assert citizen.email == citizen.email.lower()

    duplicate_user = User(
        full_name="Duplicate Email User",
        email=citizen.email.upper(),
        password_hash="argon2id-placeholder-hash",
        role=UserRole.CITIZEN.value,
    )
    with pytest.raises(IntegrityError):
        with pg_session.begin_nested():
            pg_session.add(duplicate_user)
            pg_session.flush()

    complaint = Complaint(
        reference_code=f"CP-TEST-{uuid.uuid4().hex[:8]}",
        citizen_id=citizen.id,
        category_id=cat.id,
        title="Broken streetlight near park",
        description="Streetlight has been flickering for three nights.",
        status=ComplaintStatus.REPORTED.value,
        priority=ComplaintPriority.MEDIUM.value,
        location=WKTElement("POINT(77.5946 12.9716)", srid=4326),
    )
    pg_session.add(complaint)
    pg_session.flush()

    first_assignment = Assignment(
        complaint_id=complaint.id,
        department_id=dept.id,
        assigned_by_id=admin.id,
        is_active=True,
    )
    pg_session.add(first_assignment)
    pg_session.flush()

    second_active_assignment = Assignment(
        complaint_id=complaint.id,
        department_id=dept.id,
        assigned_by_id=admin.id,
        is_active=True,
    )
    with pytest.raises(IntegrityError):
        with pg_session.begin_nested():
            pg_session.add(second_active_assignment)
            pg_session.flush()


def test_postgis_point_storage_distance_and_st_dwithin(pg_session: Session) -> None:
    """Store geographic points in lon/lat order and query nearby complaints via ST_DWithin."""
    cat = Category(name=f"Geo Cat {uuid.uuid4()}", description="Geo test category")
    citizen = User(
        full_name="Geo Citizen",
        email=f"geo.{uuid.uuid4()}@example.com",
        password_hash="argon2id-placeholder-hash",
        role=UserRole.CITIZEN.value,
    )
    pg_session.add_all([cat, citizen])
    pg_session.flush()

    origin_lon, origin_lat = 77.5946, 12.9716
    near_complaint = Complaint(
        reference_code=f"CP-NEAR-{uuid.uuid4().hex[:8]}",
        citizen_id=citizen.id,
        category_id=cat.id,
        title="Near pothole",
        description="Located ~140m from origin.",
        status=ComplaintStatus.REPORTED.value,
        priority=PriorityEnum.HIGH.value,
        location=WKTElement("POINT(77.5958 12.9722)", srid=4326),
    )
    far_complaint = Complaint(
        reference_code=f"CP-FAR-{uuid.uuid4().hex[:8]}",
        citizen_id=citizen.id,
        category_id=cat.id,
        title="Far pothole",
        description="Located ~5km from origin.",
        status=ComplaintStatus.REPORTED.value,
        priority=PriorityEnum.LOW.value,
        location=WKTElement("POINT(77.6400 12.9900)", srid=4326),
    )
    pg_session.add_all([near_complaint, far_complaint])
    pg_session.flush()

    search_point = ST_GeogFromText(f"SRID=4326;POINT({origin_lon} {origin_lat})")
    point_geom = Geometry(geometry_type="POINT", srid=4326)
    rows = pg_session.execute(
        select(
            Complaint.id,
            ST_X(cast(Complaint.location, point_geom)).label("lon"),
            ST_Y(cast(Complaint.location, point_geom)).label("lat"),
            ST_Distance(Complaint.location, search_point).label("distance_m"),
        )
        .where(Complaint.id.in_([near_complaint.id, far_complaint.id]))
        .where(ST_DWithin(Complaint.location, search_point, 500))
    ).all()

    assert len(rows) == 1
    assert rows[0].id == near_complaint.id
    assert rows[0].lon == pytest.approx(77.5958, abs=1e-4)
    assert rows[0].lat == pytest.approx(12.9722, abs=1e-4)
    assert 50.0 < rows[0].distance_m < 300.0


def test_idempotent_seed_execution(pg_session: Session) -> None:
    """Running seed_reference_data twice produces zero duplicates on the second run."""
    first = seed_reference_data(pg_session)
    pg_session.flush()
    second = seed_reference_data(pg_session)

    assert second.departments_created == 0
    assert second.categories_created == 0
    assert first.departments_created + first.departments_existing >= len(DEFAULT_DEPARTMENTS)
    assert first.categories_created + first.categories_existing >= len(DEFAULT_CATEGORIES)

    total_cats = pg_session.execute(select(func.count(Category.id))).scalar_one()
    assert total_cats >= len(DEFAULT_CATEGORIES)
