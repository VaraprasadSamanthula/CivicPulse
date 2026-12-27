"""Role-protected portal verification endpoints exercising backend RBAC enforcement."""

from fastapi import APIRouter, Depends, Response

from app.api.dependencies.auth import require_roles
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.auth import PortalAccessResponse, SafeUserResponse

router = APIRouter(prefix="/portals", tags=["Role Portals"])


@router.get(
    "/citizen",
    response_model=PortalAccessResponse,
    summary="Citizen portal authorization check",
)
def read_citizen_portal(
    response: Response,
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
) -> PortalAccessResponse:
    """Verify citizen role authorization on the backend."""
    response.headers["Cache-Control"] = "no-store"
    return PortalAccessResponse(
        portal="citizen",
        message="Citizen portal access verified.",
        user=SafeUserResponse.model_validate(current_user),
    )


@router.get(
    "/admin",
    response_model=PortalAccessResponse,
    summary="Administrator portal authorization check",
)
def read_admin_portal(
    response: Response,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> PortalAccessResponse:
    """Verify administrator role authorization on the backend."""
    response.headers["Cache-Control"] = "no-store"
    return PortalAccessResponse(
        portal="admin",
        message="Administrator portal access verified.",
        user=SafeUserResponse.model_validate(current_user),
    )


@router.get(
    "/worker",
    response_model=PortalAccessResponse,
    summary="Field worker portal authorization check",
)
def read_worker_portal(
    response: Response,
    current_user: User = Depends(require_roles(UserRole.FIELD_WORKER)),
) -> PortalAccessResponse:
    """Verify field worker role authorization on the backend."""
    response.headers["Cache-Control"] = "no-store"
    return PortalAccessResponse(
        portal="field_worker",
        message="Field worker portal access verified.",
        user=SafeUserResponse.model_validate(current_user),
    )
