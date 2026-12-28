"""Offline unit tests for Phase 6 security hardening, proxy IP parsing, SPA fallback, and spatial bounds."""

from datetime import date
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.core.rate_limit import resolve_client_ip
from app.main import create_application
from app.services.analytics import resolve_analytics_filters
from app.services.complaints import DomainError
from app.services.spatial_analytics import validate_bounding_box


def _fake_request(*, direct_ip: str, xff: str = "") -> SimpleNamespace:
    headers = {"x-forwarded-for": xff} if xff else {}
    return SimpleNamespace(
        client=SimpleNamespace(host=direct_ip),
        headers=headers,
    )


def test_resolve_client_ip_ignores_spoofed_xff_when_untrusted() -> None:
    settings = Settings(_env_file=None, TRUSTED_PROXY_COUNT=0)
    req = _fake_request(direct_ip="198.51.100.10", xff="1.2.3.4, 5.6.7.8")
    assert resolve_client_ip(req, settings) == "198.51.100.10"


def test_resolve_client_ip_strips_trusted_proxy_hops_and_checks_cidr() -> None:
    settings = Settings(
        _env_file=None,
        TRUSTED_PROXY_COUNT=1,
        TRUSTED_PROXY_CIDRS=["10.0.0.0/8"],
    )
    # Attacker spoofed 9.9.9.9 on the left; Render internal proxy appended real 203.0.113.55 on the right.
    trusted_req = _fake_request(direct_ip="10.12.0.5", xff="9.9.9.9, 203.0.113.55")
    assert resolve_client_ip(trusted_req, settings) == "203.0.113.55"

    # Untrusted peer cannot spoof X-Forwarded-For even when TRUSTED_PROXY_COUNT=1.
    untrusted_req = _fake_request(direct_ip="192.0.2.99", xff="203.0.113.1")
    assert resolve_client_ip(untrusted_req, settings) == "192.0.2.99"


def test_security_headers_and_optional_spa_serving(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><html><body>CivicPulse SPA</body></html>")
    (dist / "sw.js").write_text("/* sw */")

    settings = Settings(
        _env_file=None,
        SERVE_SPA=True,
        FRONTEND_DIST_DIR=str(dist),
        COOKIE_SECURE=True,
    )
    app = create_application(settings)
    client = TestClient(app)

    spa_res = client.get("/admin/analytics")
    assert spa_res.status_code == 200
    assert "CivicPulse SPA" in spa_res.text
    assert spa_res.headers["x-content-type-options"] == "nosniff"
    assert spa_res.headers["x-frame-options"] == "DENY"
    assert "strict-origin-when-cross-origin" in spa_res.headers["referrer-policy"]
    assert "strict-transport-security" in spa_res.headers
    assert "https://tile.openstreetmap.org" in spa_res.headers["content-security-policy"]
    assert "https://*.tile.openstreetmap.org" in spa_res.headers["content-security-policy"]
    assert spa_res.headers["cache-control"] == "no-cache"

    sw_res = client.get("/sw.js")
    assert sw_res.status_code == 200
    assert sw_res.headers["cache-control"] == "no-cache"

    # Unknown API route must never fall through to index.html
    api_404 = client.get("/api/does-not-exist")
    assert api_404.status_code == 404


def test_production_disables_api_docs_and_serves_real_dist_if_present() -> None:
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        AUTH_CSRF_SECRET="A" * 40,
        ALLOWED_ORIGINS=["https://civicpulse-pilot.onrender.com"],
        SERVE_SPA=True,
        FRONTEND_DIST_DIR="../frontend/dist",
    )
    app = create_application(settings)
    client = TestClient(app)

    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/nonexistent").status_code == 404

    real_dist = (Path(__file__).resolve().parents[2] / "frontend" / "dist").resolve()
    if (real_dist / "index.html").is_file():
        for route in (
            "/",
            "/login",
            "/citizen",
            "/admin",
            "/worker",
            "/notifications",
            "/admin/analytics",
            "/admin/analytics/hotspots",
        ):
            r = client.get(route)
            assert r.status_code == 200, route
            assert "<!doctype html>" in r.text.lower()
            assert r.headers.get("cache-control") == "no-cache"

        for asset_path in ("/manifest.webmanifest", "/sw.js", "/icons/icon-192x192.png", "/offline.html"):
            ar = client.get(asset_path)
            assert ar.status_code == 200, asset_path

        for js_file in (real_dist / "assets").glob("*.js"):
            content = js_file.read_text(encoding="utf-8", errors="ignore")
            assert "http://localhost:5173" not in content
            assert "http://127.0.0.1:8000" not in content


def test_analytics_date_and_bounding_box_validations() -> None:
    settings = Settings(_env_file=None, ANALYTICS_MAX_DAYS_SPAN=90)

    with pytest.raises(DomainError, match="Start date"):
        resolve_analytics_filters(
            settings,
            date_from=date(2026, 12, 10),
            date_to=date(2026, 12, 1),
            category_id=None,
            department_id=None,
        )

    with pytest.raises(DomainError, match="90 days"):
        resolve_analytics_filters(
            settings,
            date_from=date(2026, 1, 1),
            date_to=date(2026, 12, 31),
            category_id=None,
            department_id=None,
        )

    assert validate_bounding_box(min_lat=None, max_lat=None, min_lon=None, max_lon=None) is None

    with pytest.raises(DomainError, match="together"):
        validate_bounding_box(min_lat=17.3, max_lat=17.4, min_lon=78.4, max_lon=None)

    with pytest.raises(DomainError, match="privacy"):
        validate_bounding_box(min_lat=17.385, max_lat=17.386, min_lon=78.486, max_lon=78.487)

    with pytest.raises(DomainError, match="10.0"):
        validate_bounding_box(min_lat=10.0, max_lat=25.0, min_lon=70.0, max_lon=85.0)

    assert validate_bounding_box(
        min_lat=17.2, max_lat=17.6, min_lon=78.25, max_lon=78.65
    ) == (17.2, 17.6, 78.25, 78.65)
