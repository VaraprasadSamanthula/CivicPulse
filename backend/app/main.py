"""FastAPI application entrypoint for CivicPulse with security headers and optional SPA serving."""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import Settings, get_settings

APP_CSP_POLICY = (
    "default-src 'self'; "
    "base-uri 'self'; "
    "object-src 'none'; "
    "frame-ancestors 'none'; "
    "form-action 'self'; "
    "script-src 'self'; "
    "worker-src 'self'; "
    "manifest-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob: https://tile.openstreetmap.org https://*.tile.openstreetmap.org; "
    "font-src 'self' data:; "
    "connect-src 'self' https://tile.openstreetmap.org https://*.tile.openstreetmap.org"
)


def _mount_production_spa(application: FastAPI, app_settings: Settings) -> None:
    """Optionally serve built frontend SPA static assets & PWA files under same origin."""
    dist_dir = Path(app_settings.FRONTEND_DIST_DIR).resolve()
    index_file = dist_dir / "index.html"
    if not app_settings.SERVE_SPA or not index_file.is_file():
        return

    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        application.mount("/assets", StaticFiles(directory=assets_dir), name="spa-assets")

    icons_dir = dist_dir / "icons"
    if icons_dir.is_dir():
        application.mount("/icons", StaticFiles(directory=icons_dir), name="pwa-icons")

    api_prefix = app_settings.API_PREFIX.rstrip("/")

    @application.get("/{full_path:path}", include_in_schema=False)
    def serve_spa_route(full_path: str) -> Response:
        normalized = full_path.lstrip("/")
        if (
            normalized.startswith(api_prefix.lstrip("/") + "/")
            or normalized == api_prefix.lstrip("/")
            or normalized in {"docs", "redoc", "openapi.json"}
        ):
            raise HTTPException(status_code=404, detail="Not found")

        if normalized:
            candidate = (dist_dir / normalized).resolve()
            if dist_dir in candidate.parents and candidate.is_file():
                response = FileResponse(candidate)
                if candidate.name in {"sw.js", "manifest.webmanifest", "registerSW.js"}:
                    response.headers["Cache-Control"] = "no-cache"
                return response

        response = FileResponse(index_file)
        response.headers["Cache-Control"] = "no-cache"
        return response


def create_application(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app_settings = settings or get_settings()

    application = FastAPI(
        title=app_settings.APP_NAME,
        description=app_settings.APP_DESCRIPTION,
        version=app_settings.APP_VERSION,
        docs_url="/docs" if app_settings.effective_enable_api_docs else None,
        redoc_url="/redoc" if app_settings.effective_enable_api_docs else None,
        openapi_url="/openapi.json" if app_settings.effective_enable_api_docs else None,
    )

    if app_settings.ALLOWED_ORIGINS:
        # Never allow wildcard origins alongside credentialed cookies.
        safe_origins = [origin for origin in app_settings.ALLOWED_ORIGINS if origin != "*"]
        if safe_origins:
            application.add_middleware(
                CORSMiddleware,
                allow_origins=safe_origins,
                allow_credentials=True,
                allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
                allow_headers=["Content-Type", "Accept", "X-CSRF-Token"],
                expose_headers=["Retry-After"],
            )

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        response: Response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(self), geolocation=(self), microphone=()"
        )
        is_https = (
            app_settings.effective_cookie_secure
            or request.url.scheme == "https"
            or (
                app_settings.TRUSTED_PROXY_COUNT > 0
                and request.headers.get("x-forwarded-proto", "").lower() == "https"
            )
        )
        if is_https:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        if request.url.path not in {"/docs", "/redoc"}:
            response.headers.setdefault("Content-Security-Policy", APP_CSP_POLICY)
        return response

    application.include_router(api_router, prefix=app_settings.API_PREFIX)
    _mount_production_spa(application, app_settings)
    return application


app = create_application()
