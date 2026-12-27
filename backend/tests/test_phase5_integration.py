"""Live PostgreSQL/PostGIS integration tests for Phase 5 admin, worker, resolution, feedback, and security."""

from collections.abc import Generator
from datetime import datetime, timedelta, timezone
import io
import uuid

from fastapi.testclient import TestClient
import httpx
from PIL import Image
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.complaints import get_storage_dependency
from app.core.config import Settings, get_settings
from app.core.rate_limit import api_rate_limiter, auth_rate_limiter
from app.core.security import hash_password
from app.db.seed import seed_reference_data
from app.db.session import create_db_engine, get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.models.category import Category
from app.models.complaint import Complaint
from app.models.department import Department
from app.models.enums import ComplaintPriority, ComplaintStatus, UserRole
from app.models.user import User
from app.services.notifications import evaluate_overdue_escalations
from app.services.storage import SupabaseStorageClient

pytestmark = pytest.mark.integration


class _MockBucketTransport(httpx.BaseTransport):
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "POST" and "/storage/v1/object/" in path:
            key = path.split("/storage/v1/object/complaint-images/", 1)[1]
            self.objects[key] = (
                request.content,
                request.headers.get("content-type", "application/octet-stream"),
            )
            return httpx.Response(200, json={"Key": key})
        if request.method == "GET" and "/storage/v1/object/authenticated/" in path:
            key = path.split("/storage/v1/object/authenticated/complaint-images/", 1)[1]
            item = self.objects.get(key)
            if item is None:
                return httpx.Response(404)
            return httpx.Response(200, content=item[0], headers={"content-type": item[1]})
        if request.method == "DELETE":
            return httpx.Response(200, json=[])
        return httpx.Response(404)


@pytest.fixture
def phase5_client() -> Generator[tuple[TestClient, Session, _MockBucketTransport], None, None]:
    settings = get_settings()
    if not settings.DATABASE_URL:
        pytest.skip("DATABASE_URL is not configured; live Phase 5 integration tests skipped.")

    auth_rate_limiter.reset()
    api_rate_limiter.reset()
    engine = create_db_engine(settings)
    connection = engine.connect()
    outer_tx = connection.begin()
    db_session = Session(bind=connection, join_transaction_mode="create_savepoint")
    db_session.commit = db_session.flush  # type: ignore[method-assign]

    seed_reference_data(db_session)
    bucket = _MockBucketTransport()
    storage_settings = Settings(
        _env_file=None,
        SUPABASE_URL="https://mock.supabase.co",
        SUPABASE_SECRET_KEY="sb_secret_mock_phase5",
        SUPABASE_STORAGE_BUCKET="complaint-images",
    )

    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_storage_dependency] = lambda: SupabaseStorageClient(
        storage_settings, transport=bucket
    )

    client = TestClient(app)
    try:
        yield client, db_session, bucket
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_storage_dependency, None)
        auth_rate_limiter.reset()
        api_rate_limiter.reset()
        db_session.close()
        if outer_tx.is_active:
            outer_tx.rollback()
        connection.close()
        engine.dispose()


def _create_user_and_login(
    client: TestClient,
    db: Session,
    *,
    role: UserRole,
    full_name: str,
    department_id: uuid.UUID | None = None,
) -> tuple[User, str]:
    email = f"{role.value}.{uuid.uuid4().hex[:8]}@example.com"
    pw = "CivicPulse-Phase5-Secure-Passphrase-2026!"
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


def _login_existing(client: TestClient, email: str, password: str) -> str:
    client.cookies.clear()
    pre = client.get("/api/auth/csrf").json()["csrf_token"]
    res = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": pre},
        json={"email": email, "password": password},
    )
    assert res.status_code == 200
    return res.json()["csrf_token"]


def _sample_png() -> bytes:
    img = Image.new("RGB", (60, 60), color=(21, 128, 61))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_complete_phase5_lifecycle_admin_worker_resolution_feedback_and_reopen(
    phase5_client: tuple[TestClient, Session, _MockBucketTransport],
) -> None:
    """Exercise full citizen -> admin -> worker -> verification -> feedback -> reopen workflow."""
    client, db, _bucket = phase5_client
    water_cat = db.execute(
        select(Category).where(Category.name == "Water Supply Issues")
    ).scalar_one()
    water_dept = db.execute(
        select(Department).where(Department.id == water_cat.default_department_id)
    ).scalar_one()

    # 1. Citizen creates complaint + verifies RBAC isolation
    cit_pw = "CivicPulse-Phase5-Secure-Passphrase-2026!"
    citizen, cit_csrf = _create_user_and_login(
        client, db, role=UserRole.CITIZEN, full_name="Citizen One"
    )
    assert client.get("/api/admin/dashboard").status_code == 403
    assert client.get("/api/worker/dashboard").status_code == 403

    create_res = client.post(
        "/api/complaints",
        headers={"X-CSRF-Token": cit_csrf},
        json={
            "title": "Main water valve burst near corner school",
            "description": "Pressurized water spraying across intersection pavement continuously.",
            "category_id": str(water_cat.id),
            "latitude": 17.385,
            "longitude": 78.4867,
            "is_community_visible": True,
        },
    )
    assert create_res.status_code == 201
    complaint_id = create_res.json()["id"]

    # 2. Admin provisions worker, views dashboard, triages & overrides priority, assigns worker
    admin, adm_csrf = _create_user_and_login(
        client, db, role=UserRole.ADMIN, full_name="Civic Admin"
    )
    assert client.get("/api/worker/dashboard").status_code == 403

    worker_email = f"worker.{uuid.uuid4().hex[:8]}@example.com"
    worker_pw = "Worker-Initial-Temp-Passphrase-2026!"
    prov_res = client.post(
        "/api/admin/workers",
        headers={"X-CSRF-Token": adm_csrf},
        json={
            "full_name": "Field Worker One",
            "email": worker_email,
            "department_id": str(water_dept.id),
            "initial_password": worker_pw,
        },
    )
    assert prov_res.status_code == 201
    worker_id = prov_res.json()["id"]
    assert prov_res.json()["must_change_password"] is True

    dash = client.get("/api/admin/dashboard").json()
    assert dash["total_complaints"] >= 1
    assert dash["active_field_workers"] >= 1

    # Triage start review + confirm severity + priority override with audit reason
    rev_res = client.post(
        f"/api/admin/complaints/{complaint_id}/triage",
        headers={"X-CSRF-Token": adm_csrf},
        json={"action": "start_review", "confirmed_severity": "HIGH"},
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["status"] == ComplaintStatus.UNDER_REVIEW.value
    assert rev_res.json()["priority_score"] >= 50

    prio_res = client.post(
        f"/api/admin/complaints/{complaint_id}/priority",
        headers={"X-CSRF-Token": adm_csrf},
        json={
            "confirmed_severity": "CRITICAL",
            "override_priority": "CRITICAL",
            "reason": "Near primary school entrance creating safety hazard.",
        },
    )
    assert prio_res.status_code == 200
    assert prio_res.json()["priority"] == ComplaintPriority.CRITICAL.value
    assert prio_res.json()["priority_override_reason"] == "Near primary school entrance creating safety hazard."

    # Assign worker
    assign_res = client.post(
        f"/api/admin/complaints/{complaint_id}/assign",
        headers={"X-CSRF-Token": adm_csrf},
        json={
            "department_id": str(water_dept.id),
            "field_worker_id": worker_id,
            "notes": "Inspect isolation valve and replace gasket.",
        },
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["status"] == ComplaintStatus.ASSIGNED.value

    # 3. Provisioned worker signs in, sees notification, updates password, starts task, fails submit without photo, uploads photo & submits
    wrk_csrf = _login_existing(client, worker_email, worker_pw)
    assert client.get("/api/admin/dashboard").status_code == 403

    notifs = client.get("/api/notifications").json()
    assert notifs["unread_count"] >= 1

    wdash = client.get("/api/worker/dashboard").json()
    assert wdash["pending_tasks"] == 1

    start_res = client.post(
        f"/api/worker/tasks/{complaint_id}/start",
        headers={"X-CSRF-Token": wrk_csrf},
        json={"remarks": "Arrived on site and shut main valve."},
    )
    assert start_res.status_code == 200
    assert start_res.json()["status"] == ComplaintStatus.IN_PROGRESS.value

    # Required resolution photo enforcement
    missing_photo_res = client.post(
        f"/api/worker/tasks/{complaint_id}/submit-resolution",
        headers={"X-CSRF-Token": wrk_csrf},
        json={
            "resolution_notes": "Replaced broken gasket and tested flow pressure.",
            "image_ids": [],
        },
    )
    assert missing_photo_res.status_code == 400

    # Upload resolution photo (unapproved -> must NOT be visible to citizen yet!)
    up_img = client.post(
        f"/api/worker/tasks/{complaint_id}/images",
        headers={"X-CSRF-Token": wrk_csrf},
        files={"file": ("fixed.png", _sample_png(), "image/png")},
    )
    assert up_img.status_code == 201
    res_image_id = up_img.json()["id"]

    sub_res = client.post(
        f"/api/worker/tasks/{complaint_id}/submit-resolution",
        headers={"X-CSRF-Token": wrk_csrf},
        json={
            "resolution_notes": "Replaced damaged brass valve gasket and pressurized main line cleanly.",
            "image_ids": [res_image_id],
        },
    )
    assert sub_res.status_code == 200
    assert sub_res.json()["status"] == ComplaintStatus.PENDING_VERIFICATION.value

    # Citizen cannot view unapproved resolution evidence yet
    _login_existing(client, citizen.email, cit_pw)
    cit_detail_pending = client.get(f"/api/complaints/{complaint_id}").json()
    assert len(cit_detail_pending["images"]) == 0
    assert client.get(f"/api/complaints/{complaint_id}/images/{res_image_id}").status_code == 404

    # 4. Admin returns resolution once -> preserves attempt #1 -> worker resubmits -> Admin approves!
    adm_csrf = _login_existing(client, admin.email, "CivicPulse-Phase5-Secure-Passphrase-2026!")
    ret_res = client.post(
        f"/api/admin/complaints/{complaint_id}/verify-resolution",
        headers={"X-CSRF-Token": adm_csrf},
        json={
            "decision": "return_for_correction",
            "reason": "Please include dry pavement verification around valve box.",
        },
    )
    assert ret_res.status_code == 200
    assert ret_res.json()["status"] == ComplaintStatus.IN_PROGRESS.value

    # Worker uploads attempt #2 image & submits again
    wrk_csrf = _login_existing(client, worker_email, worker_pw)
    up_img2 = client.post(
        f"/api/worker/tasks/{complaint_id}/images",
        headers={"X-CSRF-Token": wrk_csrf},
        files={"file": ("fixed2.png", _sample_png(), "image/png")},
    ).json()
    client.post(
        f"/api/worker/tasks/{complaint_id}/submit-resolution",
        headers={"X-CSRF-Token": wrk_csrf},
        json={
            "resolution_notes": "Verified valve pit dry after 2 hours full pressure operation.",
            "image_ids": [up_img2["id"]],
        },
    )

    adm_csrf = _login_existing(client, admin.email, "CivicPulse-Phase5-Secure-Passphrase-2026!")
    app_res = client.post(
        f"/api/admin/complaints/{complaint_id}/verify-resolution",
        headers={"X-CSRF-Token": adm_csrf},
        json={
            "decision": "approve",
            "reason": "Clear resolution notes and verification photo confirmed.",
        },
    )
    assert app_res.status_code == 200
    assert app_res.json()["status"] == ComplaintStatus.RESOLVED.value
    assert len(app_res.json()["audit_logs"]) >= 5

    # 5. Citizen sees approved resolution evidence + notes, submits 5-star feedback, and requests reopening!
    cit_csrf = _login_existing(client, citizen.email, cit_pw)
    cit_resolved = client.get(f"/api/complaints/{complaint_id}").json()
    assert cit_resolved["status"] == ComplaintStatus.RESOLVED.value
    assert cit_resolved["can_submit_feedback"] is True
    assert cit_resolved["can_request_reopen"] is True
    assert len(cit_resolved["images"]) == 1
    assert cit_resolved["images"][0]["id"] == up_img2["id"]
    assert client.get(cit_resolved["images"][0]["image_url"]).status_code == 200

    fb_res = client.post(
        f"/api/complaints/{complaint_id}/feedback",
        headers={"X-CSRF-Token": cit_csrf},
        json={"rating": 5, "comment": "Fixed cleanly and fast."},
    )
    assert fb_res.status_code == 201
    # Duplicate feedback in same cycle rejected
    assert (
        client.post(
            f"/api/complaints/{complaint_id}/feedback",
            headers={"X-CSRF-Token": cit_csrf},
            json={"rating": 4},
        ).status_code
        == 409
    )

    reopen_req = client.post(
        f"/api/complaints/{complaint_id}/reopen-request",
        headers={"X-CSRF-Token": cit_csrf},
        json={"reason": "Minor seepage returned overnight around the valve flange."},
    )
    assert reopen_req.status_code == 201
    assert (
        client.post(
            f"/api/complaints/{complaint_id}/reopen-request",
            headers={"X-CSRF-Token": cit_csrf},
            json={"reason": "Duplicate pending reopen request attempt."},
        ).status_code
        == 409
    )

    # 6. Admin approves reopening -> complaint becomes REOPENED and audit trail reflects all entries
    adm_csrf = _login_existing(client, admin.email, "CivicPulse-Phase5-Secure-Passphrase-2026!")
    dec_res = client.post(
        f"/api/admin/complaints/{complaint_id}/reopen-decision",
        headers={"X-CSRF-Token": adm_csrf},
        json={
            "decision": "approve",
            "reason": "Dispatching follow-up inspection due to flange seepage.",
        },
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["status"] == ComplaintStatus.REOPENED.value
    assert dec_res.json()["reopened_count"] == 1

    audit_count = len(
        db.execute(select(AuditLog).where(AuditLog.complaint_id == uuid.UUID(complaint_id)))
        .scalars()
        .all()
    )
    assert audit_count >= 7


def test_duplicate_linking_cycles_worker_deactivation_and_overdue_escalation(
    phase5_client: tuple[TestClient, Session, _MockBucketTransport],
) -> None:
    """Verify duplicate link/cycle/unlink rules, worker deactivation revoking sessions, and overdue alerts."""
    client, db, _bucket = phase5_client
    road_cat = db.execute(
        select(Category).where(Category.name == "Potholes and Road Damage")
    ).scalar_one()
    road_dept = db.execute(
        select(Department).where(Department.id == road_cat.default_department_id)
    ).scalar_one()

    citizen, cit_csrf = _create_user_and_login(
        client, db, role=UserRole.CITIZEN, full_name="Citizen Two"
    )
    c1 = client.post(
        "/api/complaints",
        headers={"X-CSRF-Token": cit_csrf},
        json={
            "title": "Primary road sinkhole",
            "description": "Large sinkhole near north bridge ramp affecting traffic.",
            "category_id": str(road_cat.id),
            "latitude": 17.401,
            "longitude": 78.481,
            "is_community_visible": True,
        },
    ).json()
    c2 = client.post(
        "/api/complaints",
        headers={"X-CSRF-Token": cit_csrf},
        json={
            "title": "Duplicate report for north bridge ramp",
            "description": "Same pavement collapse near north bridge ramp entrance.",
            "category_id": str(road_cat.id),
            "latitude": 17.4011,
            "longitude": 78.4811,
            "is_community_visible": True,
        },
    ).json()

    admin, adm_csrf = _create_user_and_login(
        client, db, role=UserRole.ADMIN, full_name="Admin Two"
    )

    # Self-link prevented
    assert (
        client.post(
            f"/api/admin/complaints/{c1['id']}/duplicate-link",
            headers={"X-CSRF-Token": adm_csrf},
            json={"canonical_complaint_id": c1["id"], "reason": "Self link test."},
        ).status_code
        == 400
    )

    # Link c2 -> c1
    link_res = client.post(
        f"/api/admin/complaints/{c2['id']}/duplicate-link",
        headers={"X-CSRF-Token": adm_csrf},
        json={
            "canonical_complaint_id": c1["id"],
            "reason": "Confirmed same pothole cluster on north ramp.",
        },
    )
    assert link_res.status_code == 200
    assert link_res.json()["status"] == ComplaintStatus.DUPLICATE.value
    assert link_res.json()["duplicate_of_id"] == c1["id"]

    # Reverse cycle blocked (c1 cannot link to c2)
    assert (
        client.post(
            f"/api/admin/complaints/{c1['id']}/duplicate-link",
            headers={"X-CSRF-Token": adm_csrf},
            json={
                "canonical_complaint_id": c2["id"],
                "reason": "Cycle attempt should fail cleanly.",
            },
        ).status_code
        == 400
    )

    # Audited unlink restores UNDER_REVIEW
    unlink_res = client.post(
        f"/api/admin/complaints/{c2['id']}/duplicate-unlink",
        headers={"X-CSRF-Token": adm_csrf},
        json={"reason": "Field survey confirmed separate drainage culvert issue."},
    )
    assert unlink_res.status_code == 200
    assert unlink_res.json()["status"] == ComplaintStatus.UNDER_REVIEW.value
    assert unlink_res.json()["duplicate_of_id"] is None

    # Assign c1 to worker -> deactivate worker -> sessions revoked & c1 safely returned to UNDER_REVIEW
    worker, wrk_csrf = _create_user_and_login(
        client,
        db,
        role=UserRole.FIELD_WORKER,
        full_name="Temp Worker",
        department_id=road_dept.id,
    )
    worker_cookies = dict(client.cookies)

    adm_csrf = _login_existing(client, admin.email, "CivicPulse-Phase5-Secure-Passphrase-2026!")
    client.post(
        f"/api/admin/complaints/{c1['id']}/assign",
        headers={"X-CSRF-Token": adm_csrf},
        json={"department_id": str(road_dept.id), "field_worker_id": str(worker.id)},
    )
    deact_res = client.patch(
        f"/api/admin/workers/{worker.id}",
        headers={"X-CSRF-Token": adm_csrf},
        json={"is_active": False},
    )
    assert deact_res.status_code == 200
    assert deact_res.json()["is_active"] is False

    # Task safely returned to UNDER_REVIEW so it isn't stranded
    c1_after = client.get(f"/api/admin/complaints/{c1['id']}").json()
    assert c1_after["status"] == ComplaintStatus.UNDER_REVIEW.value

    # Deactivated worker's prior session cookies are immediately rejected
    client.cookies.clear()
    for k, v in worker_cookies.items():
        client.cookies.set(k, v)
    assert client.get("/api/worker/dashboard").status_code == 401

    # Overdue evaluation creates notification once without duplicating
    comp_obj = db.execute(select(Complaint).where(Complaint.id == uuid.UUID(c1["id"]))).scalar_one()
    comp_obj.due_at = datetime.now(timezone.utc) - timedelta(hours=2)
    db.flush()
    first_esc = evaluate_overdue_escalations(db)
    second_esc = evaluate_overdue_escalations(db)
    assert first_esc >= 1
    assert second_esc == 0

    # Mark all notifications read works cleanly
    adm_csrf = _login_existing(client, admin.email, "CivicPulse-Phase5-Secure-Passphrase-2026!")
    notif_list = client.get("/api/notifications").json()
    assert notif_list["unread_count"] >= 1
    read_all_res = client.post(
        "/api/notifications/read-all",
        headers={"X-CSRF-Token": adm_csrf},
        json={},
    )
    assert read_all_res.status_code == 200
    assert read_all_res.json()["unread_count"] == 0

    # Category soft deactivation preserves historical c1 while blocking new complaints on deactivated cat
    client.patch(
        f"/api/admin/categories/{road_cat.id}",
        headers={"X-CSRF-Token": adm_csrf},
        json={"is_active": False},
    )
    cit_csrf = _login_existing(client, citizen.email, "CivicPulse-Phase5-Secure-Passphrase-2026!")
    assert (
        client.post(
            "/api/complaints",
            headers={"X-CSRF-Token": cit_csrf},
            json={
                "title": "Blocked inactive category report",
                "description": "Should fail because category was soft deactivated.",
                "category_id": str(road_cat.id),
                "latitude": 17.402,
                "longitude": 78.482,
            },
        ).status_code
        == 400
    )
