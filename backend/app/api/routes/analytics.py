"""Administrator analytics and PostGIS hotspot endpoints."""

from datetime import date
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles
from app.core.config import Settings, get_settings
from app.core.rate_limit import api_rate_limiter, resolve_client_ip
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    AnalyticsTrendsResponse,
    CategoryAnalyticsResponse,
    DepartmentAnalyticsResponse,
    FeedbackAnalyticsResponse,
    HotspotAnalyticsResponse,
    SlaAnalyticsResponse,
    WorkerAnalyticsResponse,
)
from app.services.analytics import (
    get_analytics_overview,
    get_analytics_trends,
    get_category_analytics,
    get_department_analytics,
    get_feedback_analytics,
    get_sla_analytics,
    get_worker_analytics,
)
from app.services.complaints import DomainError
from app.services.spatial_analytics import get_spatial_hotspots

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/analytics", tags=["Administrator Analytics"])


def _apply_no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


def _enforce_analytics_rate_limit(
    request: Request,
    admin_user: User,
    settings: Settings,
) -> None:
    client_ip = resolve_client_ip(request, settings)
    bucket_key = f"analytics:{admin_user.id}:{client_ip}"
    decision = api_rate_limiter.check_and_record(
        bucket_key,
        settings.ANALYTICS_RATE_LIMIT_MAX_ATTEMPTS,
        settings.ANALYTICS_RATE_LIMIT_WINDOW_SECONDS,
    )
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Analytics rate limit exceeded. Please pause briefly and try again.",
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )


def _handle_analytics_error(exc: Exception) -> HTTPException:
    if isinstance(exc, DomainError):
        return HTTPException(status_code=exc.status_code, detail=exc.message)
    if isinstance(exc, SQLAlchemyError):
        logger.warning("Analytics query error: %s", type(exc).__name__)
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Analytics data is temporarily unavailable.",
        )
    logger.exception("Unexpected analytics failure")
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Unable to compute analytics right now.",
    )


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def read_analytics_overview(
    request: Request,
    response: Response,
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    category_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    current_admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AnalyticsOverviewResponse:
    _apply_no_store(response)
    _enforce_analytics_rate_limit(request, current_admin, settings)
    try:
        return get_analytics_overview(
            db,
            settings,
            date_from=date_from,
            date_to=date_to,
            category_id=category_id,
            department_id=department_id,
        )
    except Exception as exc:
        raise _handle_analytics_error(exc) from exc


@router.get("/trends", response_model=AnalyticsTrendsResponse)
def read_analytics_trends(
    request: Request,
    response: Response,
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    category_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    granularity: str = Query(default="day", pattern="^(day|week|month)$"),
    current_admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AnalyticsTrendsResponse:
    _apply_no_store(response)
    _enforce_analytics_rate_limit(request, current_admin, settings)
    try:
        return get_analytics_trends(
            db,
            settings,
            date_from=date_from,
            date_to=date_to,
            category_id=category_id,
            department_id=department_id,
            granularity=granularity,
        )
    except Exception as exc:
        raise _handle_analytics_error(exc) from exc


@router.get("/departments", response_model=DepartmentAnalyticsResponse)
def read_department_analytics(
    request: Request,
    response: Response,
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    category_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    current_admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DepartmentAnalyticsResponse:
    _apply_no_store(response)
    _enforce_analytics_rate_limit(request, current_admin, settings)
    try:
        return get_department_analytics(
            db,
            settings,
            date_from=date_from,
            date_to=date_to,
            category_id=category_id,
            department_id=department_id,
        )
    except Exception as exc:
        raise _handle_analytics_error(exc) from exc


@router.get("/categories", response_model=CategoryAnalyticsResponse)
def read_category_analytics(
    request: Request,
    response: Response,
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    category_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    current_admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CategoryAnalyticsResponse:
    _apply_no_store(response)
    _enforce_analytics_rate_limit(request, current_admin, settings)
    try:
        return get_category_analytics(
            db,
            settings,
            date_from=date_from,
            date_to=date_to,
            category_id=category_id,
            department_id=department_id,
        )
    except Exception as exc:
        raise _handle_analytics_error(exc) from exc


@router.get("/sla", response_model=SlaAnalyticsResponse)
def read_sla_analytics(
    request: Request,
    response: Response,
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    category_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    current_admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SlaAnalyticsResponse:
    _apply_no_store(response)
    _enforce_analytics_rate_limit(request, current_admin, settings)
    try:
        return get_sla_analytics(
            db,
            settings,
            date_from=date_from,
            date_to=date_to,
            category_id=category_id,
            department_id=department_id,
        )
    except Exception as exc:
        raise _handle_analytics_error(exc) from exc


@router.get("/feedback", response_model=FeedbackAnalyticsResponse)
def read_feedback_analytics(
    request: Request,
    response: Response,
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    category_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    current_admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FeedbackAnalyticsResponse:
    _apply_no_store(response)
    _enforce_analytics_rate_limit(request, current_admin, settings)
    try:
        return get_feedback_analytics(
            db,
            settings,
            date_from=date_from,
            date_to=date_to,
            category_id=category_id,
            department_id=department_id,
        )
    except Exception as exc:
        raise _handle_analytics_error(exc) from exc


@router.get("/workers", response_model=WorkerAnalyticsResponse)
def read_worker_analytics(
    request: Request,
    response: Response,
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    category_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    current_admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkerAnalyticsResponse:
    _apply_no_store(response)
    _enforce_analytics_rate_limit(request, current_admin, settings)
    try:
        return get_worker_analytics(
            db,
            settings,
            date_from=date_from,
            date_to=date_to,
            category_id=category_id,
            department_id=department_id,
        )
    except Exception as exc:
        raise _handle_analytics_error(exc) from exc


@router.get("/hotspots", response_model=HotspotAnalyticsResponse)
def read_spatial_hotspots(
    request: Request,
    response: Response,
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    category_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    status_scope: str = Query(default="all", pattern="^(all|active|resolved)$"),
    grid_size_meters: int | None = Query(default=None, ge=250, le=5000),
    min_lat: float | None = Query(default=None),
    max_lat: float | None = Query(default=None),
    min_lon: float | None = Query(default=None),
    max_lon: float | None = Query(default=None),
    current_admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HotspotAnalyticsResponse:
    _apply_no_store(response)
    _enforce_analytics_rate_limit(request, current_admin, settings)
    try:
        return get_spatial_hotspots(
            db,
            settings,
            date_from=date_from,
            date_to=date_to,
            category_id=category_id,
            department_id=department_id,
            status_scope=status_scope,
            grid_size_meters=grid_size_meters,
            min_lat=min_lat,
            max_lat=max_lat,
            min_lon=min_lon,
            max_lon=max_lon,
        )
    except Exception as exc:
        raise _handle_analytics_error(exc) from exc
