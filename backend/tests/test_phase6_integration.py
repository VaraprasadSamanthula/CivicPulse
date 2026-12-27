"""Live PostgreSQL/PostGIS integration tests for Phase 6 spatial intelligence & admin analytics."""

from collections.abc import Generator
from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient
from geoalchemy2.elements import WKTElement
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rate_limit import api_rate_limiter, auth_rate_limiter
from app.core.security import hash_password
from app.db.seed import seed_reference_data
from app.db.session import create_db_engine, get_db
from app.main import app
from app.models.assignment import Assignment
from app.models.category import Category
from app.models.complaint import Complaint
from app.models.complaint_feedback import ComplaintFeedback
from app.models.enums import (
    ComplaintPriority,
    ComplaintStatus,
    ResolutionSubmissionStatus,
    UserRole,
)
from app.models.resolution_submission import ResolutionSubmission
from app.models.status_history import StatusHistory
from app.models.user import User

pytestmark = pytest.mark.integration


@pytest.fixture
def phase6_client() -> Generator[tuple[TestClient, Session], None, None]:
    settings = __import__("app.core.config", fromlist=["get_settings"]).get_settings()
    if not settings.DATABASE_URL:
        pytest.skip("DATABASE_URL is not configured; live Phase 6 integration tests skipped.")

    auth_rate_limiter.reset()
    api_rate_limiter.reset()
    engine = create_db_engine(settings)
    connection = engine.connect()
    outer_tx = connection.begin()
    db_session = Session(bind=connection, join_transaction_mode="create_savepoint")
    db_session.commit = db_session.flush  # type: ignore[method-assign]

    seed_reference_data(db_session)
    app.dependency_overrides[get_db] = lambda: db_session

    client = TestClient(app)
    try:
        yield client, db_session
    finally:
        app.dependency_overrides.pop(get_db, None)
        auth_rate_limiter.reset()
        api_rate_limiter.reset()
        db_session.close()
        if outer_tx.is_active:
            outer_tx.rollback()
        connection.close()
        engine.dispose()


def _create_and_login(
    client: TestClient,
    db: Session,
    *,
    role: UserRole,
    full_name: str,
    department_id: uuid.UUID | None = None,
) -> tuple[User, str]:
    email = f"p6.{role.value}.{uuid.uuid4().hex[:8]}@example.com"
    pw = "CivicPulse-Phase6-Secure-Passphrase-2026!"
    user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(pw),
        role=role.value,
        department_id=department_id,
        is_active=True,
    )
    db.add(user)
    db.flush()

    client.cookies.clear()
    pre = client.get("/api/auth/csrf").json()["csrf_token"]
    res = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": pre},
        json={"email": email, "password": pw},
    )
    assert res.status_code == 200
    return user, res.json()["csrf_token"]


def _make_complaint(
    db: Session,
    *,
    citizen: User,
    category: Category,
    status: ComplaintStatus,
    lat: float,
    lon: float,
    created_at: datetime,
    due_at: datetime | None = None,
    resolved_at: datetime | None = None,
    reopened_count: int = 0,
    duplicate_of_id: uuid.UUID | None = None,
) -> Complaint:
    c = Complaint(
        reference_code=f"CP-TEST-{uuid.uuid4().hex[:8].upper()}",
        citizen_id=citizen.id,
        category_id=category.id,
        department_id=category.default_department_id,
        title=f"Analytics fixture {uuid.uuid4().hex[:6]}",
        description="Controlled rollback-isolated Phase 6 analytics test record.",
        status=status.value,
        priority=ComplaintPriority.MEDIUM.value,
        suggested_priority=ComplaintPriority.MEDIUM.value,
        priority_score=35,
        is_community_visible=True,
        location=WKTElement(f"POINT({lon} {lat})", srid=4326),
        created_at=created_at,
        updated_at=resolved_at or created_at,
        due_at=due_at,
        resolved_at=resolved_at,
        reopened_count=reopened_count,
        duplicate_of_id=duplicate_of_id,
    )
    db.add(c)
    db.flush()
    db.add(
        StatusHistory(
            complaint_id=c.id,
            previous_status=None,
            new_status=ComplaintStatus.REPORTED.value,
            changed_by_id=citizen.id,
            created_at=created_at,
        )
    )
    if status != ComplaintStatus.REPORTED:
        db.add(
            StatusHistory(
                complaint_id=c.id,
                previous_status=ComplaintStatus.REPORTED.value,
                new_status=status.value,
                changed_by_id=citizen.id,
                created_at=resolved_at or (created_at + timedelta(hours=2)),
            )
        )
    db.flush()
    return c


def test_analytics_rbac_accuracy_sla_historical_backlog_and_empty_state(
    phase6_client: tuple[TestClient, Session],
) -> None:
    """Verify admin-only analytics RBAC, lifecycle-accurate KPIs, historical backlog, SLA rules, and empty state."""
    client, db = phase6_client
    water_cat = db.execute(select(Category).where(Category.name == "Water Supply Issues")).scalar_one()
    road_cat = db.execute(select(Category).where(Category.name == "Potholes and Road Damage")).scalar_one()

    now = datetime.now(timezone.utc)
    day_2_ago = now - timedelta(days=2)
    day_1_ago = now - timedelta(days=1)

    citizen, _ = _create_and_login(client, db, role=UserRole.CITIZEN, full_name="P6 Citizen")
    assert client.get("/api/admin/analytics/overview").status_code == 403
    assert client.get("/api/admin/analytics/hotspots").status_code == 403

    worker, _ = _create_and_login(
        client,
        db,
        role=UserRole.FIELD_WORKER,
        full_name="P6 Worker",
        department_id=water_cat.default_department_id,
    )
    assert client.get("/api/admin/analytics/sla").status_code == 403

    client.cookies.clear()
    assert client.get("/api/admin/analytics/overview").status_code == 401

    admin, _ = _create_and_login(client, db, role=UserRole.ADMIN, full_name="P6 Admin")

    # 1. Resolved on-time
    c_ontime = _make_complaint(
        db,
        citizen=citizen,
        category=water_cat,
        status=ComplaintStatus.RESOLVED,
        lat=17.385,
        lon=78.486,
        created_at=day_2_ago,
        due_at=day_2_ago + timedelta(hours=24),
        resolved_at=day_2_ago + timedelta(hours=10),
    )
    # 2. Resolved late
    c_late = _make_complaint(
        db,
        citizen=citizen,
        category=water_cat,
        status=ComplaintStatus.RESOLVED,
        lat=17.386,
        lon=78.487,
        created_at=day_2_ago,
        due_at=day_2_ago + timedelta(hours=4),
        resolved_at=day_2_ago + timedelta(hours=12),
    )
    # 3. Resolved missing due_at (must NOT count as SLA-compliant)
    _make_complaint(
        db,
        citizen=citizen,
        category=road_cat,
        status=ComplaintStatus.CLOSED,
        lat=17.387,
        lon=78.488,
        created_at=day_1_ago,
        due_at=None,
        resolved_at=day_1_ago + timedelta(hours=6),
    )
    # 4. Active & currently overdue
    c_overdue = _make_complaint(
        db,
        citizen=citizen,
        category=road_cat,
        status=ComplaintStatus.IN_PROGRESS,
        lat=17.388,
        lon=78.489,
        created_at=day_2_ago,
        due_at=now - timedelta(hours=3),
    )
    # 5. Reopened complaint
    _make_complaint(
        db,
        citizen=citizen,
        category=water_cat,
        status=ComplaintStatus.REOPENED,
        lat=17.389,
        lon=78.490,
        created_at=day_1_ago,
        reopened_count=1,
    )
    # 6. Rejected & Duplicate (must NOT count as resolved/SLA success)
    _make_complaint(
        db,
        citizen=citizen,
        category=road_cat,
        status=ComplaintStatus.REJECTED,
        lat=17.390,
        lon=78.491,
        created_at=day_1_ago,
    )
    _make_complaint(
        db,
        citizen=citizen,
        category=road_cat,
        status=ComplaintStatus.DUPLICATE,
        lat=17.391,
        lon=78.492,
        created_at=day_1_ago,
        duplicate_of_id=c_overdue.id,
    )

    # Assignment + ResolutionSubmission + Feedback fixtures
    asg1 = Assignment(
        complaint_id=c_overdue.id,
        department_id=road_cat.default_department_id,
        field_worker_id=worker.id,
        assigned_by_id=admin.id,
        is_active=True,
    )
    asg2 = Assignment(
        complaint_id=c_ontime.id,
        department_id=water_cat.default_department_id,
        field_worker_id=worker.id,
        assigned_by_id=admin.id,
        is_active=False,
    )
    db.add_all([asg1, asg2])
    db.flush()
    db.add_all(
        [
            ResolutionSubmission(
                complaint_id=c_ontime.id,
                assignment_id=asg2.id,
                submitted_by_id=worker.id,
                attempt_number=1,
                resolution_notes="Fixed cleanly.",
                status=ResolutionSubmissionStatus.APPROVED.value,
            ),
            ResolutionSubmission(
                complaint_id=c_overdue.id,
                assignment_id=asg1.id,
                submitted_by_id=worker.id,
                attempt_number=1,
                resolution_notes="Initial attempt.",
                status=ResolutionSubmissionStatus.REJECTED.value,
            ),
            ComplaintFeedback(
                complaint_id=c_ontime.id,
                citizen_id=citizen.id,
                resolution_cycle=1,
                rating=5,
            ),
            ComplaintFeedback(
                complaint_id=c_late.id,
                citizen_id=citizen.id,
                resolution_cycle=1,
                rating=3,
            ),
        ]
    )
    db.flush()

    date_params = {
        "date_from": (now - timedelta(days=3)).date().isoformat(),
        "date_to": now.date().isoformat(),
    }

    ov = client.get("/api/admin/analytics/overview", params=date_params)
    assert ov.status_code == 200
    assert ov.headers["cache-control"] == "no-store"
    ov_data = ov.json()
    assert ov_data["rejected_count"] >= 1
    assert ov_data["duplicate_count"] >= 1
    assert ov_data["excluded_from_resolution_count"] == ov_data["rejected_count"] + ov_data["duplicate_count"]
    assert ov_data["overdue_active_count"] >= 1

    sla = client.get("/api/admin/analytics/sla", params=date_params).json()
    assert sla["on_time_resolved_count"] >= 1
    assert sla["late_resolved_count"] >= 1
    assert sla["missing_due_date_count"] >= 1
    assert sla["excluded_rejected_or_duplicate_count"] >= 2
    assert sla["reopened_after_resolution_count"] >= 1
    # Verify missing due dates never inflate compliance above evaluable ratio
    expected_ratio = round(
        (sla["on_time_resolved_count"] / sla["sla_evaluable_resolved_count"]) * 100.0, 1
    )
    assert sla["sla_compliance_percent"] == expected_ratio

    trends = client.get(
        "/api/admin/analytics/trends",
        params={**date_params, "granularity": "day"},
    ).json()
    assert len(trends["series"]) >= 4
    assert sum(p["reopened_count"] for p in trends["series"]) >= 1

    fb = client.get("/api/admin/analytics/feedback", params=date_params).json()
    assert fb["total_ratings"] >= 2
    assert fb["average_rating"] is not None

    depts = client.get("/api/admin/analytics/departments", params=date_params).json()
    assert len(depts["items"]) >= 6

    cats = client.get("/api/admin/analytics/categories", params=date_params).json()
    assert len(cats["items"]) >= 7

    wrk = client.get("/api/admin/analytics/workers", params=date_params).json()
    w_row = next(item for item in wrk["items"] if item["worker_id"] == str(worker.id))
    assert w_row["verified_completions_count"] == 1
    assert w_row["returned_submissions_count"] == 1
    assert "email" not in w_row

    # Empty date range returns zeros/nulls cleanly
    empty_ov = client.get(
        "/api/admin/analytics/overview",
        params={"date_from": "2030-01-01", "date_to": "2030-01-10"},
    ).json()
    assert empty_ov["period_complaints"] == 0
    assert empty_ov["resolution_rate_percent"] is None


def test_postgis_spatial_hotspots_and_privacy_threshold_suppression(
    phase6_client: tuple[TestClient, Session],
) -> None:
    """Verify PostGIS ST_SnapToGrid clustering, k>=5 privacy threshold, and bbox filtering."""
    client, db = phase6_client
    water_cat = db.execute(select(Category).where(Category.name == "Water Supply Issues")).scalar_one()
    street_cat = db.execute(select(Category).where(Category.name == "Streetlight Problems")).scalar_one()
    now = datetime.now(timezone.utc)

    citizen, _ = _create_and_login(client, db, role=UserRole.CITIZEN, full_name="Spatial Citizen")
    _admin, _ = _create_and_login(client, db, role=UserRole.ADMIN, full_name="Spatial Admin")

    # Dense cluster: 6 water complaints in one 500m grid cell around center (17.4380, 78.3900)
    for idx in range(6):
        _make_complaint(
            db,
            citizen=citizen,
            category=water_cat,
            status=ComplaintStatus.ASSIGNED if idx < 4 else ComplaintStatus.RESOLVED,
            lat=17.4380 + idx * 0.00005,
            lon=78.3900 + idx * 0.00005,
            created_at=now - timedelta(hours=idx + 1),
        )

    # Sparse cluster: 2 streetlight complaints far away around (17.3201, 78.5201) -> MUST BE SUPPRESSED
    for idx in range(2):
        _make_complaint(
            db,
            citizen=citizen,
            category=street_cat,
            status=ComplaintStatus.REPORTED,
            lat=17.3201 + idx * 0.0001,
            lon=78.5201 + idx * 0.0001,
            created_at=now - timedelta(hours=2),
        )

    # 1. Full metro bounding box sees dense cluster (>=5) and suppresses sparse cluster (2)
    res = client.get(
        "/api/admin/analytics/hotspots",
        params={
            "grid_size_meters": 500,
            "min_lat": 17.30,
            "max_lat": 17.50,
            "min_lon": 78.30,
            "max_lon": 78.60,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["min_cluster_size"] == 5
    assert body["privacy_suppressed"] is False
    assert body["suppressed_cluster_count"] >= 1
    assert any(
        c["complaint_count"] >= 6 and c["dominant_category_name"] == "Water Supply Issues"
        for c in body["clusters"]
    )
    # Ensure sparse streetlight coordinates are never exposed as a cluster
    assert all(c["dominant_category_name"] != "Streetlight Problems" for c in body["clusters"])
    serialized = str(body)
    assert "Spatial Citizen" not in serialized
    assert citizen.email not in serialized

    # 2. Filtering narrowly to Streetlight Problems (count=2 < 5) suppresses entire area summary
    sparse_res = client.get(
        "/api/admin/analytics/hotspots",
        params={
            "category_id": str(street_cat.id),
            "min_lat": 17.30,
            "max_lat": 17.35,
            "min_lon": 78.50,
            "max_lon": 78.55,
        },
    )
    assert sparse_res.status_code == 200
    sparse_body = sparse_res.json()
    assert sparse_body["privacy_suppressed"] is True
    assert sparse_body["clusters"] == []
    assert sparse_body["summary"] is None

    # 3. Micro bounding box (<0.005 deg) rejected for privacy protection
    micro_res = client.get(
        "/api/admin/analytics/hotspots",
        params={"min_lat": 17.44, "max_lat": 17.441, "min_lon": 78.39, "max_lon": 78.391},
    )
    assert micro_res.status_code == 400
