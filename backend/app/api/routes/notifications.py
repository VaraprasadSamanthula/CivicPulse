"""In-app notification endpoints for authenticated citizens, admins, and field workers."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.api.dependencies.auth import (
    require_authenticated_user,
    require_session_csrf,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.phase5 import (
    NotificationListResponse,
    NotificationMarkAllResponse,
    NotificationRead,
)
from app.services.complaints import DomainError
from app.services.notifications import (
    list_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def _apply_no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


@router.get(
    "",
    response_model=NotificationListResponse,
    summary="List notifications and unread count for authenticated user",
)
def get_notifications(
    response: Response,
    unread_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    _apply_no_store(response)
    return list_user_notifications(
        db, current_user=current_user, unread_only=unread_only, limit=limit
    )


@router.post(
    "/{notification_id}/read",
    response_model=NotificationRead,
    summary="Mark one notification as read",
)
def post_mark_notification_read(
    notification_id: uuid.UUID,
    response: Response,
    current_user: User = Depends(require_authenticated_user),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
) -> NotificationRead:
    _apply_no_store(response)
    try:
        return mark_notification_read(
            db, notification_id=notification_id, current_user=current_user
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post(
    "/read-all",
    response_model=NotificationMarkAllResponse,
    summary="Mark all unread notifications as read",
)
def post_mark_all_read(
    response: Response,
    current_user: User = Depends(require_authenticated_user),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
) -> NotificationMarkAllResponse:
    _apply_no_store(response)
    return mark_all_notifications_read(db, current_user=current_user)
