"""Offline unit tests for Phase 4 image sanitization, storage client, similarity, and schemas."""

import io
import uuid

import httpx
from PIL import Image
from pydantic import ValidationError
import pytest

from app.core.config import Settings
from app.schemas.complaints import ComplaintCreateRequest, DuplicateSuggestionsRequest
from app.services.complaints import compute_text_similarity
from app.services.image_sanitizer import ImageValidationError, sanitize_uploaded_image
from app.services.storage import (
    StorageNotConfiguredError,
    StorageOperationError,
    SupabaseStorageClient,
)


def _create_test_jpeg_with_exif() -> bytes:
    img = Image.new("RGB", (120, 80), color=(30, 90, 180))
    exif = Image.Exif()
    exif[271] = "TestCameraMaker"
    exif[272] = "CivicModelX"
    exif[305] = "EmbeddedLocationMeta"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


def _create_test_png() -> bytes:
    img = Image.new("RGBA", (64, 64), color=(15, 118, 110, 200))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_sanitize_jpeg_strips_exif_and_preserves_dimensions() -> None:
    """Server-side image sanitization must strip EXIF/GPS metadata and return clean JPEG."""
    raw_bytes = _create_test_jpeg_with_exif()
    with Image.open(io.BytesIO(raw_bytes)) as original:
        assert len(original.getexif()) > 0

    sanitized = sanitize_uploaded_image(
        raw_bytes, max_bytes=1_000_000, max_dimension=4096
    )
    assert sanitized.content_type == "image/jpeg"
    assert sanitized.extension == "jpg"
    assert sanitized.width == 120
    assert sanitized.height == 80
    assert sanitized.file_size_bytes == len(sanitized.content)

    with Image.open(io.BytesIO(sanitized.content)) as cleaned:
        assert len(cleaned.getexif()) == 0


def test_sanitize_png_succeeds_and_invalid_bytes_fail() -> None:
    """Valid PNG passes cleanly; corrupt bytes, empty files, oversized files, and huge images fail."""
    png_bytes = _create_test_png()
    sanitized = sanitize_uploaded_image(png_bytes, max_bytes=500_000, max_dimension=2048)
    assert sanitized.content_type == "image/png"
    assert sanitized.extension == "png"

    with pytest.raises(ImageValidationError) as empty_exc:
        sanitize_uploaded_image(b"", max_bytes=500_000, max_dimension=2048)
    assert empty_exc.value.status_code == 400

    with pytest.raises(ImageValidationError) as corrupt_exc:
        sanitize_uploaded_image(b"<svg><script>alert(1)</script></svg>", max_bytes=500_000, max_dimension=2048)
    assert corrupt_exc.value.status_code == 400

    with pytest.raises(ImageValidationError) as oversized_exc:
        sanitize_uploaded_image(png_bytes, max_bytes=10, max_dimension=2048)
    assert oversized_exc.value.status_code == 413

    with pytest.raises(ImageValidationError) as dim_exc:
        sanitize_uploaded_image(png_bytes, max_bytes=500_000, max_dimension=32)
    assert dim_exc.value.status_code in {400, 413}


def test_storage_client_unconfigured_and_mocked_transport() -> None:
    """SupabaseStorageClient supports modern sb_secret_ keys (apikey only) and legacy keys."""
    unconfigured = SupabaseStorageClient(
        Settings(
            _env_file=None,
            DATABASE_URL="",
            SUPABASE_URL="",
            SUPABASE_SECRET_KEY="",
            SUPABASE_SERVICE_ROLE_KEY="",
        )
    )
    assert unconfigured.is_configured() is False
    with pytest.raises(StorageNotConfiguredError):
        unconfigured.upload_object(
            object_path="complaints/a/b.jpg",
            content=b"abc",
            content_type="image/jpeg",
        )

    modern_calls: list[tuple[str, str]] = []

    def modern_handler(request: httpx.Request) -> httpx.Response:
        modern_calls.append((request.method, request.url.path))
        assert request.headers["apikey"] == "sb_secret_unit_test_key"
        assert "authorization" not in request.headers
        if request.method == "GET" and request.url.path == "/storage/v1/bucket/complaint-images":
            return httpx.Response(200, json={"id": "complaint-images", "name": "complaint-images", "public": False})
        if request.method == "POST":
            return httpx.Response(200, json={"Key": "complaint-images/test.jpg"})
        if request.method == "GET":
            return httpx.Response(200, content=b"clean-bytes", headers={"content-type": "image/jpeg"})
        if request.method == "DELETE":
            return httpx.Response(200, json=[])
        return httpx.Response(500)

    modern_settings = Settings(
        _env_file=None,
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_SECRET_KEY="sb_secret_unit_test_key",
        SUPABASE_SERVICE_ROLE_KEY="",
        SUPABASE_STORAGE_BUCKET="complaint-images",
    )
    modern_client = SupabaseStorageClient(
        modern_settings, transport=httpx.MockTransport(modern_handler)
    )
    assert modern_client.is_configured() is True
    assert modern_client.get_bucket_metadata()["public"] is False
    modern_client.upload_object(
        object_path="complaints/123/img.jpg",
        content=b"payload",
        content_type="image/jpeg",
    )
    content, media_type = modern_client.download_object("complaints/123/img.jpg")
    assert content == b"clean-bytes"
    assert media_type == "image/jpeg"
    modern_client.delete_object("complaints/123/img.jpg")

    assert modern_calls == [
        ("GET", "/storage/v1/bucket/complaint-images"),
        ("POST", "/storage/v1/object/complaint-images/complaints/123/img.jpg"),
        ("GET", "/storage/v1/object/authenticated/complaint-images/complaints/123/img.jpg"),
        ("DELETE", "/storage/v1/object/complaint-images"),
    ]

    # Backward compatibility with legacy JWT service_role key
    legacy_settings = Settings(
        _env_file=None,
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_SECRET_KEY="",
        SUPABASE_SERVICE_ROLE_KEY="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.legacy.sig",
        SUPABASE_STORAGE_BUCKET="complaint-images",
    )

    def legacy_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.legacy.sig"
        assert request.headers["apikey"] == "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.legacy.sig"
        return httpx.Response(200, json={"Key": "ok"})

    legacy_client = SupabaseStorageClient(
        legacy_settings, transport=httpx.MockTransport(legacy_handler)
    )
    legacy_client.upload_object(
        object_path="complaints/123/legacy.jpg",
        content=b"payload",
        content_type="image/jpeg",
    )

    failing_client = SupabaseStorageClient(
        modern_settings,
        transport=httpx.MockTransport(lambda _req: httpx.Response(502, text="Upstream failure")),
    )
    with pytest.raises(StorageOperationError) as err:
        failing_client.upload_object(
            object_path="complaints/123/img.jpg",
            content=b"x",
            content_type="image/jpeg",
        )
    assert "sb_secret_unit_test_key" not in str(err.value)

    missing_client = SupabaseStorageClient(
        modern_settings,
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(
                400, json={"statusCode": "404", "error": "not_found", "message": "Object not found"}
            )
        ),
    )
    with pytest.raises(FileNotFoundError):
        missing_client.download_object("complaints/123/missing.jpg")


def test_schema_rejects_privileged_fields_and_invalid_coordinates() -> None:
    """ComplaintCreateRequest rejects extra fields, invalid lat/lon, and bad submission keys."""
    valid_cat = uuid.uuid4()
    with pytest.raises(ValidationError):
        ComplaintCreateRequest(
            title="Broken water main near crossroads",
            description="Water is overflowing continuously on the east lane pavement.",
            category_id=valid_cat,
            latitude=17.385,
            longitude=78.4867,
            status="RESOLVED",  # type: ignore[call-arg]
        )

    with pytest.raises(ValidationError):
        ComplaintCreateRequest(
            title="Broken water main near crossroads",
            description="Water is overflowing continuously on the east lane pavement.",
            category_id=valid_cat,
            latitude=95.0,
            longitude=78.4867,
        )

    with pytest.raises(ValidationError):
        DuplicateSuggestionsRequest(
            category_id=valid_cat,
            latitude=float("nan"),
            longitude=78.4867,
        )


def test_text_similarity_scoring_is_bounded_and_explainable() -> None:
    """Lightweight keyword similarity rewards matching terms cleanly."""
    high = compute_text_similarity(
        "Burst water pipeline flooding main junction",
        "Water pipeline burst at main junction",
        "Heavy flooding blocking commuter vehicles near bus stop.",
    )
    low = compute_text_similarity(
        "Flickering sodium streetlight pole",
        "Overflowing garbage bin behind market",
        "Uncollected waste bags causing odor.",
    )
    assert 0.0 < high <= 1.0
    assert low < high
