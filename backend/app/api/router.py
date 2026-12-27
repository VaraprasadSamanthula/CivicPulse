"""Root API router aggregating domain route modules."""

from fastapi import APIRouter

from app.api.routes.admin import router as admin_router
from app.api.routes.analytics import router as analytics_router
from app.api.routes.auth import router as auth_router
from app.api.routes.complaints import router as complaints_router
from app.api.routes.health import router as health_router
from app.api.routes.notifications import router as notifications_router
from app.api.routes.portals import router as portals_router
from app.api.routes.readiness import router as readiness_router
from app.api.routes.worker import router as worker_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(readiness_router)
api_router.include_router(auth_router)
api_router.include_router(portals_router)
api_router.include_router(complaints_router)
api_router.include_router(notifications_router)
api_router.include_router(analytics_router)
api_router.include_router(admin_router)
api_router.include_router(worker_router)
