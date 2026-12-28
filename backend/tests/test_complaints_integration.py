"""Live Supabase PostgreSQL + PostGIS integration tests for Phase 4 citizen portal."""

from collections.abc import Generator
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
from app.models.category import Category
from app.models.complaint import Complaint
from app.models.complaint_image import ComplaintImage
from app.models.enums import ComplaintPriority, ComplaintStatus, UserRole
from app.models.status_history import StatusHistory
from app.models.user import User
from app.services.storage import SupabaseStorageClient

pytestmark = pytest.mark.integration


class InMemoryBucketTransport(httpx.BaseTransport):
    """Fake Supabase Storage HTTP transport preserving real backend REST serialization."""

    def __init__(self, fail_upload: bool = False) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}
        self.fail_upload = fail_upload
        self.deleted_prefixes: list[str] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "POST" and "/storage/v1/object/" in path:
            if self.fail_upload:
                return httpx.Response(500, json={"error": "simulated error"})
            obj_key = path.split("/storage/v1/object/complaint-images/", 1)[1]
            self.objects[obj_key] = (
                request.content,
                request.headers.get("content-type", "application/octet-stream"),
            )
            return httpx.Response(200, json={"Key": obj_key})

        if request.method == "GET" and "/storage/v1/object/authenticated/" in path:
            obj_key = path.split("/storage/v1/object/authenticated/complaint-images/", 1)[1]
            item = self.objects.get(obj_key)
            if item is None:
                return httpx.Response(404, json={"error": "Not found"})
            content, content_type = item
            return httpx.Response(200, content=content, headers={"content-type": content_type})

        if request.method == "DELETE" and path.endswith("/storage/v1/object/complaint-images"):
            import json

            payload = json.loads(request.content.decode("utf-8"))
            for prefix in payload.get("prefixes", []):
                self.deleted_prefixes.append(prefix)
                self.objects.pop(prefix, None)
            return httpx.Response(200, json=[])

        return httpx.Response(404)


@pytest.fixture
def citizen_db_client() -> Generator[tuple[TestClient, Session, InMemoryBucketTransport], None, None]:
    """Provide TestClient backed by a rolled-back PostgreSQL transaction and mocked storage."""
    settings = get_settings()
    if not settings.DATABASE_URL:
        pytest.skip("DATABASE_URL is not configured; live Phase 4 integration tests skipped.")

    auth_rate_limiter.reset()
    api_rate_limiter.reset()
    engine = create_db_engine(settings)
    connection = engine.connect()
    outer_tx = connection.begin()
    db_session = Session(bind=connection, join_transaction_mode="create_savepoint")
    db_session.commit = db_session.flush  # type: ignore[method-assign]

    seed_reference_data(db_session)

    storage_transport = InMemoryBucketTransport()
    storage_settings = Settings(
        SUPABASE_URL="https://mock.supabase.co",
        SUPABASE_SERVICE_ROLE_KEY="mock-service-role-key",
        SUPABASE_STORAGE_BUCKET="complaint-images",
    )

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def _override_storage() -> SupabaseStorageClient:
        return SupabaseStorageClient(storage_settings, transport=storage_transport)

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_storage_dependency] = _override_storage

    client = TestClient(app)
    try:
        yield client, db_session, storage_transport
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


def _create_and_login_citizen(
    client: TestClient,
    db: Session,
    *,
    full_name: str = "Asha Citizen",
) -> tuple[User, str]:
    email = f"citizen.{uuid.uuid4().hex[:8]}@example.com"
    password = "CivicPulse-Phase4-Passphrase-2026!"
    user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(password),
        role=UserRole.CITIZEN.value,
        is_active=True,
    )
    db.add(user)
    db.flush()

    csrf_res = client.get("/api/auth/csrf")
    assert csrf_res.status_code == 200
    pre_csrf = csrf_res.json()["csrf_token"]

    login_res = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": pre_csrf},
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200
    return user, login_res.json()["csrf_token"]


def _get_category(db: Session, name: str = "Potholes and Road Damage") -> Category:
    cat = db.execute(select(Category).where(Category.name == name)).scalar_one()
    return cat


def _make_jpeg_bytes(with_exif: bool = True) -> bytes:
    img = Image.new("RGB", (80, 80), color=(29, 78, 216))
    buf = io.BytesIO()
    if with_exif:
        exif = Image.Exif()
        exif[271] = "CameraPrivacyTest"
        img.save(buf, format="JPEG", exif=exif.tobytes())
    else:
        img.save(buf, format="JPEG")
    return buf.getvalue()


def test_categories_complaint_creation_idempotency_and_dashboard(
    citizen_db_client: tuple[TestClient, Session, InMemoryBucketTransport],
) -> None:
    """Complaint submission generates ref code, auto-routes department, creates StatusHistory, and replays idempotently."""
    client, db, _storage = citizen_db_client
    user, csrf = _create_and_login_citizen(client, db)

    cat_res = client.get("/api/categories")
    assert cat_res.status_code == 200
    assert cat_res.headers.get("cache-control") == "no-store"
    categories = cat_res.json()
    assert len(categories) == 7

    pothole_cat = next(c for c in categories if c["name"] == "Potholes and Road Damage")
    assert pothole_cat["default_department_name"] == "Roads & Public Works"

    sub_key = f"sub_{uuid.uuid4().hex[:16]}"
    payload = {
        "title": "Deep pothole near metro pillar 14",
        "description": "Large pothole across two lanes causing sudden braking during peak hours.",
        "category_id": pothole_cat["id"],
        "latitude": 17.385044,
        "longitude": 78.486671,
        "address_text": "Metro Pillar 14, Main Avenue",
        "is_community_visible": False,
        "client_submission_key": sub_key,
    }

    # Missing CSRF blocked
    assert client.post("/api/complaints", json=payload).status_code == 403

    create_res = client.post(
        "/api/complaints", headers={"X-CSRF-Token": csrf}, json=payload
    )
    assert create_res.status_code == 201
    detail = create_res.json()
    assert detail["reference_code"].startswith("CP-")
    assert detail["status"] == ComplaintStatus.REPORTED.value
    assert detail["priority"] == ComplaintPriority.MEDIUM.value
    assert detail["department_name"] == "Roads & Public Works"
    assert len(detail["status_history"]) == 1
    assert detail["status_history"][0]["previous_status"] is None
    assert detail["status_history"][0]["new_status"] == ComplaintStatus.REPORTED.value
    assert detail["latitude"] == pytest.approx(17.385044, abs=1e-5)
    assert detail["longitude"] == pytest.approx(78.486671, abs=1e-5)

    # Idempotent retry returns same complaint without creating a second DB row
    replay_res = client.post(
        "/api/complaints", headers={"X-CSRF-Token": csrf}, json=payload
    )
    assert replay_res.status_code == 200
    assert replay_res.json()["id"] == detail["id"]
    assert replay_res.json()["reference_code"] == detail["reference_code"]

    db_count = len(
        db.execute(select(Complaint).where(Complaint.citizen_id == user.id)).scalars().all()
    )
    assert db_count == 1
    history_rows = db.execute(
        select(StatusHistory).where(StatusHistory.complaint_id == uuid.UUID(detail["id"]))
    ).scalars().all()
    assert len(history_rows) == 1

    # Citizen dashboard reflects real DB records
    dash_res = client.get("/api/citizen/dashboard")
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert dash["total_complaints"] == 1
    assert dash["pending_complaints"] == 1
    assert dash["in_progress_complaints"] == 0
    assert dash["resolved_complaints"] == 0
    assert dash["recent_complaints"][0]["id"] == detail["id"]


def test_ownership_enforcement_and_photo_evidence_pipeline(
    citizen_db_client: tuple[TestClient, Session, InMemoryBucketTransport],
) -> None:
    """Private photo upload sanitizes EXIF, enforces ownership/limits, and streams authorized bytes."""
    client, db, storage = citizen_db_client
    _owner, owner_csrf = _create_and_login_citizen(client, db, full_name="Owner Citizen")
    pothole_cat = _get_category(db)

    create_res = client.post(
        "/api/complaints",
        headers={"X-CSRF-Token": owner_csrf},
        json={
            "title": "Damaged footpath concrete slab",
            "description": "Cracked concrete slab exposing rebar near pedestrian zebra crossing.",
            "category_id": str(pothole_cat.id),
            "latitude": 17.401,
            "longitude": 78.471,
            "is_community_visible": True,
        },
    )
    assert create_res.status_code == 201
    complaint_id = create_res.json()["id"]

    # Multipart CSRF missing fails with 403
    jpeg_bytes = _make_jpeg_bytes(with_exif=True)
    no_csrf_upload = client.post(
        f"/api/complaints/{complaint_id}/images",
        files={"file": ("evidence.jpg", jpeg_bytes, "image/jpeg")},
    )
    assert no_csrf_upload.status_code == 403

    upload_res = client.post(
        f"/api/complaints/{complaint_id}/images",
        headers={"X-CSRF-Token": owner_csrf},
        files={"file": ("evidence.jpg", jpeg_bytes, "image/jpeg")},
    )
    assert upload_res.status_code == 201
    img_meta = upload_res.json()
    assert img_meta["content_type"] == "image/jpeg"
    assert img_meta["width"] == 80
    assert img_meta["height"] == 80
    assert len(storage.objects) == 1

    # Stored object in mock Supabase bucket has EXIF stripped
    stored_bytes, _stored_mime = next(iter(storage.objects.values()))
    with Image.open(io.BytesIO(stored_bytes)) as cleaned_img:
        assert len(cleaned_img.getexif()) == 0

    # Authorized owner retrieval succeeds with no-store header
    fetch_img = client.get(img_meta["image_url"])
    assert fetch_img.status_code == 200
    assert fetch_img.headers.get("cache-control") == "no-store"
    assert fetch_img.content == stored_bytes

    # Different citizen cannot view complaint detail, upload images, or download private photo
    _other_user, other_csrf = _create_and_login_citizen(client, db, full_name="Other Citizen")
    assert client.get(f"/api/complaints/{complaint_id}").status_code == 404
    assert client.get(img_meta["image_url"]).status_code == 404
    assert (
        client.post(
            f"/api/complaints/{complaint_id}/images",
            headers={"X-CSRF-Token": other_csrf},
            files={"file": ("intrusion.jpg", jpeg_bytes, "image/jpeg")},
        ).status_code
        == 404
    )

    # Unconfigured storage fails cleanly with 503
    app.dependency_overrides[get_storage_dependency] = lambda: SupabaseStorageClient(
        Settings(SUPABASE_URL="", SUPABASE_SERVICE_ROLE_KEY="")
    )
    # Re-login as owner to trigger 503 check on owned complaint
    _owner_relogin_csrf = owner_csrf
    client.cookies.clear()
    _user2, owner2_csrf = _create_and_login_citizen(client, db, full_name="Owner Two")
    c2 = client.post(
        "/api/complaints",
        headers={"X-CSRF-Token": owner2_csrf},
        json={
            "title": "Streetlight junction box open",
            "description": "Metal streetlight panel door hanging open near park entrance.",
            "category_id": str(pothole_cat.id),
            "latitude": 17.402,
            "longitude": 78.472,
            "is_community_visible": False,
        },
    ).json()
    res_503 = client.post(
        f"/api/complaints/{c2['id']}/images",
        headers={"X-CSRF-Token": owner2_csrf},
        files={"file": ("panel.jpg", jpeg_bytes, "image/jpeg")},
    )
    assert res_503.status_code == 503


def test_postgis_duplicate_suggestions_nearby_privacy_and_support_rules(
    citizen_db_client: tuple[TestClient, Session, InMemoryBucketTransport],
) -> None:
    """Verify ST_DWithin duplicates, privacy-safe projections, unique support, no self-support, and withdrawal."""
    client, db, _storage = citizen_db_client
    _citizen_a, csrf_a = _create_and_login_citizen(client, db, full_name="Reporter Alpha")
    water_cat = _get_category(db, "Water Supply Issues")
    garbage_cat = _get_category(db, "Garbage and Waste Management")

    # 1. Consented community issue by Alpha at (17.385000, 78.486700)
    visible_c = client.post(
        "/api/complaints",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "title": "Leaking municipal water valve",
            "description": "Steady potable water leak flooding corner pavement since morning.",
            "category_id": str(water_cat.id),
            "latitude": 17.385000,
            "longitude": 78.486700,
            "address_text": "Private House 12-B Street 4",
            "is_community_visible": True,
        },
    ).json()

    # 2. Non-consented private issue by Alpha right next to it (must NOT appear in duplicate/nearby)
    private_c = client.post(
        "/api/complaints",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "title": "Private meter leak",
            "description": "Water leakage right outside private gate requiring plumber check.",
            "category_id": str(water_cat.id),
            "latitude": 17.385010,
            "longitude": 78.486710,
            "is_community_visible": False,
        },
    ).json()

    # 3. Far issue (> 50m) ~550m north (must NOT appear in 50m duplicate suggestions)
    far_c = client.post(
        "/api/complaints",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "title": "Faraway pipe seepage",
            "description": "Water pipe seepage half kilometer away from the main junction.",
            "category_id": str(water_cat.id),
            "latitude": 17.390000,
            "longitude": 78.486700,
            "is_community_visible": True,
        },
    ).json()

    # Self-support blocked for Alpha
    self_support_res = client.post(
        f"/api/complaints/{visible_c['id']}/support",
        headers={"X-CSRF-Token": csrf_a},
        json={},
    )
    assert self_support_res.status_code == 400

    # Switch to Citizen Beta
    client.cookies.clear()
    _citizen_b, csrf_b = _create_and_login_citizen(client, db, full_name="Supporter Beta")

    # Duplicate check ~20m away with matching category
    dup_res = client.post(
        "/api/complaints/duplicate-suggestions",
        headers={"X-CSRF-Token": csrf_b},
        json={
            "category_id": str(water_cat.id),
            "latitude": 17.385150,  # ~17m north
            "longitude": 78.486720,
            "title": "Water valve leak flooding pavement",
            "description": "Potable water leaking near corner junction.",
        },
    )
    assert dup_res.status_code == 200
    suggestions = dup_res.json()["suggestions"]
    returned_ids = {s["complaint_id"] for s in suggestions}
    assert visible_c["id"] in returned_ids
    assert private_c["id"] not in returned_ids
    assert far_c["id"] not in returned_ids

    match = next(s for s in suggestions if s["complaint_id"] == visible_c["id"])
    # Verify privacy-safe projection: no reporter PII, no exact description/title, no reference_code
    assert "description" not in match
    assert "title" not in match
    assert "reference_code" not in match
    assert "citizen_id" not in match
    assert "Private House" not in match["approx_area_label"]
    assert match["can_support"] is True
    assert match["support_count"] == 0

    # Support private issue blocked
    assert (
        client.post(
            f"/api/complaints/{private_c['id']}/support",
            headers={"X-CSRF-Token": csrf_b},
            json={},
        ).status_code
        == 404
    )

    # Beta supports visible issue -> count becomes 1; repeat call stays 1 (DB unique constraint safe)
    sup1 = client.post(
        f"/api/complaints/{visible_c['id']}/support",
        headers={"X-CSRF-Token": csrf_b},
        json={},
    )
    assert sup1.status_code == 200
    assert sup1.json()["support_count"] == 1
    assert sup1.json()["viewer_has_supported"] is True

    sup2 = client.post(
        f"/api/complaints/{visible_c['id']}/support",
        headers={"X-CSRF-Token": csrf_b},
        json={},
    )
    assert sup2.status_code == 200
    assert sup2.json()["support_count"] == 1

    # Priority remains untouched (MEDIUM)
    refreshed_complaint = db.execute(
        select(Complaint).where(Complaint.id == uuid.UUID(visible_c["id"]))
    ).scalar_one()
    assert refreshed_complaint.priority == ComplaintPriority.MEDIUM.value

    # Beta sees supported issue in /api/citizen/supported
    supported_list = client.get("/api/citizen/supported").json()
    assert len(supported_list) == 1
    assert supported_list[0]["complaint_id"] == visible_c["id"]

    # Beta checks nearby issues within 1000m (sees both visible_c and far_c, NOT private_c, and coarse lat/lon)
    nearby_res = client.get(
        "/api/community/nearby",
        params={"latitude": 17.385, "longitude": 78.4867, "radius_meters": 1000},
    )
    assert nearby_res.status_code == 200
    nearby_items = nearby_res.json()["items"]
    nearby_ids = {item["complaint_id"] for item in nearby_items}
    assert visible_c["id"] in nearby_ids
    assert far_c["id"] in nearby_ids
    assert private_c["id"] not in nearby_ids
    # Category filter excludes them
    filtered_nearby = client.get(
        "/api/community/nearby",
        params={
            "latitude": 17.385,
            "longitude": 78.4867,
            "radius_meters": 1000,
            "category_id": str(garbage_cat.id),
        },
    ).json()
    assert filtered_nearby["total"] == 0

    # Withdraw support -> count becomes 0 and disappears from supported list
    withdraw_res = client.delete(
        f"/api/complaints/{visible_c['id']}/support",
        headers={"X-CSRF-Token": csrf_b},
    )
    assert withdraw_res.status_code == 200
    assert withdraw_res.json()["support_count"] == 0
    assert withdraw_res.json()["viewer_has_supported"] is False
    assert client.get("/api/citizen/supported").json() == []


def test_live_supabase_storage_bucket_roundtrip_and_cleanup(
    citizen_db_client: tuple[TestClient, Session, InMemoryBucketTransport],
) -> None:
    """Verify real private Supabase Storage upload, EXIF strip, authz, and object cleanup."""
    settings = get_settings()
    real_storage = SupabaseStorageClient(settings)
    if not real_storage.is_configured():
        pytest.skip("Supabase Storage credentials not configured; live bucket test skipped.")

    client, db, _mock = citizen_db_client
    app.dependency_overrides[get_storage_dependency] = lambda: real_storage

    uploaded_storage_paths: list[str] = []
    try:
        meta = real_storage.get_bucket_metadata()
        assert meta.get("public") is False

        _owner, csrf_owner = _create_and_login_citizen(client, db, full_name="Live Storage Citizen")
        cat = _get_category(db)
        comp = client.post(
            "/api/complaints",
            headers={"X-CSRF-Token": csrf_owner},
            json={
                "title": "Live storage integration test complaint",
                "description": "Rolled-back live storage test validating private upload and cleanup.",
                "category_id": str(cat.id),
                "latitude": 17.385,
                "longitude": 78.4867,
                "is_community_visible": False,
            },
        )
        assert comp.status_code == 201
        complaint_id = comp.json()["id"]

        up = client.post(
            f"/api/complaints/{complaint_id}/images",
            headers={"X-CSRF-Token": csrf_owner},
            files={"file": ("live_evidence.jpg", _make_jpeg_bytes(with_exif=True), "image/jpeg")},
        )
        assert up.status_code == 201
        img_meta = up.json()

        img_row = db.execute(
            select(ComplaintImage).where(ComplaintImage.id == uuid.UUID(img_meta["id"]))
        ).scalar_one()
        uploaded_storage_paths.append(img_row.storage_path)

        dl = client.get(img_meta["image_url"])
        assert dl.status_code == 200
        assert dl.headers.get("cache-control") == "no-store"
        with Image.open(io.BytesIO(dl.content)) as stripped:
            assert len(stripped.getexif()) == 0

        client.cookies.clear()
        _other, _other_csrf = _create_and_login_citizen(client, db, full_name="Live Intruder")
        assert client.get(img_meta["image_url"]).status_code == 404

        client.cookies.clear()
        assert client.get(img_meta["image_url"]).status_code == 401
    finally:
        for obj_path in uploaded_storage_paths:
            real_storage.delete_object(obj_path)
            with pytest.raises(FileNotFoundError):
                real_storage.download_object(obj_path)


def test_phase8a_category_suggestions_and_tfidf_duplicate_ranking(
    citizen_db_client: tuple[TestClient, Session, InMemoryBucketTransport],
) -> None:
    """Verify DB-grounded category suggestions (English/Telugu) and PostGIS + TF-IDF duplicate ranking & privacy."""
    client, db, _storage = citizen_db_client
    _author, csrf_a = _create_and_login_citizen(client, db, full_name="Phase8A Author")

    pothole_cat = db.execute(
        select(Category).where(Category.name == "Potholes and Road Damage")
    ).scalar_one()
    other_cat = db.execute(select(Category).where(Category.name == "Others")).scalar_one()
    light_cat = db.execute(
        select(Category).where(Category.name == "Streetlight Problems")
    ).scalar_one()

    # 1. Live category suggestion endpoint queries civicpulse.categories for English & Telugu
    en_sug = client.post(
        "/api/complaints/category-suggestions",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "title": "Deep pothole on bus road",
            "description": "Damaged asphalt pit causing two-wheeler accidents.",
        },
    )
    assert en_sug.status_code == 200
    assert en_sug.json()["top_category_id"] == str(pothole_cat.id)
    assert en_sug.json()["is_uncertain"] is False

    te_sug = client.post(
        "/api/complaints/category-suggestions",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "title": "వీధి దీపం వెలగడం లేదు",
            "description": "మా వీధిలో లైట్లు లేక చీకటిగా ఉంది.",
        },
    )
    assert te_sug.status_code == 200
    assert te_sug.json()["top_category_id"] == str(light_cat.id)

    # 2. Seed nearby complaints at ~0m, ~18m:
    #    - Community-visible Pothole report (English + Telugu mix)
    #    - Community-visible unrelated Streetlight report at same location
    #    - PRIVATE Pothole report (is_community_visible=False) — MUST NEVER LEAK!
    assert (
        client.post(
            "/api/complaints",
            headers={"X-CSRF-Token": csrf_a},
            json={
                "title": "Deep pothole pit damaging vehicles near central bus shelter",
                "description": "గుంతలు వల్ల బస్సు స్టాప్ దగ్గర ప్రమాదాలు జరుగుతున్నాయి.",
                "category_id": str(pothole_cat.id),
                "latitude": 17.39200,
                "longitude": 78.49200,
                "is_community_visible": True,
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/complaints",
            headers={"X-CSRF-Token": csrf_a},
            json={
                "title": "LED streetlight pole bulb broken",
                "description": "Lamp flickering heavily at night near gate.",
                "category_id": str(light_cat.id),
                "latitude": 17.39200,
                "longitude": 78.49200,
                "is_community_visible": True,
            },
        ).status_code
        == 201
    )
    priv_res = client.post(
        "/api/complaints",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "title": "Private secret pothole central bus shelter report",
            "description": "Confidential citizen pothole submission never consented public.",
            "category_id": str(pothole_cat.id),
            "latitude": 17.39200,
            "longitude": 78.49200,
            "is_community_visible": False,
        },
    )
    assert priv_res.status_code == 201
    priv_id = priv_res.json()["id"]

    # Second citizen searches within 50m while mistakenly selecting "Others":
    # TF-IDF high text overlap still finds the public Pothole match (`category_match=False`),
    # skips the unrelated Streetlight match, and NEVER exposes the private complaint!
    client.cookies.clear()
    _viewer, csrf_b = _create_and_login_citizen(client, db, full_name="Phase8A Viewer")
    dup_res = client.post(
        "/api/complaints/duplicate-suggestions",
        headers={"X-CSRF-Token": csrf_b},
        json={
            "category_id": str(other_cat.id),
            "latitude": 17.39205,
            "longitude": 78.49205,
            "title": "Deep pothole pit near central bus shelter",
            "description": "గుంతలు hurting commuters near bus stop.",
        },
    )
    assert dup_res.status_code == 200
    suggestions = dup_res.json()["suggestions"]
    assert len(suggestions) == 1
    match = suggestions[0]
    assert match["complaint_id"] != priv_id
    assert match["category_id"] == str(pothole_cat.id)
    assert match["category_match"] is False
    assert match["similarity_score"] >= 0.25
    assert match["match_score"] > 0.4
    assert len(match["match_reasons"]) >= 2
