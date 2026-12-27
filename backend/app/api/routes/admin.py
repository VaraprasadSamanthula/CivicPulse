"""Administrator portal routes: triage, smart priority, duplicates, dispatch, verification, governance."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles, require_session_csrf
from app.api.routes.complaints import get_storage_dependency
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.enums import ComplaintPriority, ComplaintStatus, UserRole
from app.models.user import User
from app.schemas.phase5 import (
    AdminAssignRequest,
    AdminComplaintDetailRead,
    AdminComplaintListResponse,
    AdminDashboardResponse,
    AdminDuplicateLinkRequest,
    AdminDuplicateUnlinkRequest,
    AdminDueDateUpdateRequest,
    AdminPriorityUpdateRequest,
    AdminReopenDecisionRequest,
    AdminTriageRequest,
    AdminVerificationDecisionRequest,
    CategoryCreateRequest,
    CategoryManageItem,
    CategoryUpdateRequest,
    DepartmentCreateRequest,
    DepartmentManageItem,
    DepartmentUpdateRequest,
    FieldWorkerManageItem,
    FieldWorkerProvisionRequest,
    FieldWorkerUpdateRequest,
)
from app.services.admin import (
    assign_or_reassign_complaint,
    create_category,
    create_department,
    get_admin_complaint_detail,
    get_admin_complaint_image_record,
    get_admin_dashboard,
    link_complaint_duplicate,
    list_admin_categories,
    list_admin_complaints,
    list_admin_departments,
    list_field_workers,
    provision_field_worker_account,
    review_reopen_request,
    triage_complaint,
    unlink_complaint_duplicate,
    update_category,
    update_complaint_due_date,
    update_complaint_priority,
    update_department,
    update_field_worker_account,
    verify_resolution_submission,
)
from app.services.complaints import DomainError
from app.services.image_upload import stream_private_image
from app.services.storage import SupabaseStorageClient

router = APIRouter(prefix="/admin", tags=["Administrator Portal"])


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


@router.get("/dashboard", response_model=AdminDashboardResponse)
def read_admin_dashboard(
    response: Response,
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminDashboardResponse:
    _no_store(response)
    return get_admin_dashboard(db)


@router.get("/complaints", response_model=AdminComplaintListResponse)
def read_admin_complaints(
    response: Response,
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    search: str | None = Query(default=None, max_length=120),
    category_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    priority: ComplaintPriority | None = Query(default=None),
    status_filter: ComplaintStatus | None = Query(default=None, alias="status"),
    overdue_only: bool = Query(default=False),
    reopened_only: bool = Query(default=False),
    sort: str = Query(default="priority_desc", pattern="^(priority_desc|newest|oldest|due_soon)$"),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=15, ge=1, le=50),
) -> AdminComplaintListResponse:
    _no_store(response)
    return list_admin_complaints(
        db,
        search=search,
        category_id=category_id,
        department_id=department_id,
        priority=priority,
        status_filter=status_filter,
        overdue_only=overdue_only,
        reopened_only=reopened_only,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/complaints/{complaint_id}", response_model=AdminComplaintDetailRead)
def read_admin_complaint_detail(
    complaint_id: uuid.UUID,
    response: Response,
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminComplaintDetailRead:
    _no_store(response)
    try:
        return get_admin_complaint_detail(
            db, complaint_id=complaint_id, api_prefix=settings.API_PREFIX
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/complaints/{complaint_id}/images/{image_id}")
def read_admin_complaint_image(
    complaint_id: uuid.UUID,
    image_id: uuid.UUID,
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    storage: SupabaseStorageClient = Depends(get_storage_dependency),
) -> Response:
    try:
        record = get_admin_complaint_image_record(
            db, complaint_id=complaint_id, image_id=image_id
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return stream_private_image(storage=storage, image_record=record)


@router.post("/complaints/{complaint_id}/triage", response_model=AdminComplaintDetailRead)
def post_admin_triage(
    complaint_id: uuid.UUID,
    payload: AdminTriageRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminComplaintDetailRead:
    _no_store(response)
    try:
        return triage_complaint(
            db,
            complaint_id=complaint_id,
            admin_user=admin_user,
            payload=payload,
            api_prefix=settings.API_PREFIX,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/complaints/{complaint_id}/priority", response_model=AdminComplaintDetailRead)
def post_admin_priority(
    complaint_id: uuid.UUID,
    payload: AdminPriorityUpdateRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminComplaintDetailRead:
    _no_store(response)
    try:
        return update_complaint_priority(
            db,
            complaint_id=complaint_id,
            admin_user=admin_user,
            payload=payload,
            api_prefix=settings.API_PREFIX,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/complaints/{complaint_id}/duplicate-link", response_model=AdminComplaintDetailRead)
def post_admin_duplicate_link(
    complaint_id: uuid.UUID,
    payload: AdminDuplicateLinkRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminComplaintDetailRead:
    _no_store(response)
    try:
        return link_complaint_duplicate(
            db,
            complaint_id=complaint_id,
            admin_user=admin_user,
            payload=payload,
            api_prefix=settings.API_PREFIX,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/complaints/{complaint_id}/duplicate-unlink", response_model=AdminComplaintDetailRead)
def post_admin_duplicate_unlink(
    complaint_id: uuid.UUID,
    payload: AdminDuplicateUnlinkRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminComplaintDetailRead:
    _no_store(response)
    try:
        return unlink_complaint_duplicate(
            db,
            complaint_id=complaint_id,
            admin_user=admin_user,
            payload=payload,
            api_prefix=settings.API_PREFIX,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.patch("/complaints/{complaint_id}/due-date", response_model=AdminComplaintDetailRead)
def patch_admin_due_date(
    complaint_id: uuid.UUID,
    payload: AdminDueDateUpdateRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminComplaintDetailRead:
    _no_store(response)
    try:
        return update_complaint_due_date(
            db,
            complaint_id=complaint_id,
            admin_user=admin_user,
            payload=payload,
            api_prefix=settings.API_PREFIX,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/complaints/{complaint_id}/assign", response_model=AdminComplaintDetailRead)
def post_admin_assign(
    complaint_id: uuid.UUID,
    payload: AdminAssignRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminComplaintDetailRead:
    _no_store(response)
    try:
        return assign_or_reassign_complaint(
            db,
            complaint_id=complaint_id,
            admin_user=admin_user,
            payload=payload,
            api_prefix=settings.API_PREFIX,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/complaints/{complaint_id}/verify-resolution", response_model=AdminComplaintDetailRead)
def post_admin_verify_resolution(
    complaint_id: uuid.UUID,
    payload: AdminVerificationDecisionRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminComplaintDetailRead:
    _no_store(response)
    try:
        return verify_resolution_submission(
            db,
            complaint_id=complaint_id,
            admin_user=admin_user,
            payload=payload,
            api_prefix=settings.API_PREFIX,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/complaints/{complaint_id}/reopen-decision", response_model=AdminComplaintDetailRead)
def post_admin_reopen_decision(
    complaint_id: uuid.UUID,
    payload: AdminReopenDecisionRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminComplaintDetailRead:
    _no_store(response)
    try:
        return review_reopen_request(
            db,
            complaint_id=complaint_id,
            admin_user=admin_user,
            payload=payload,
            api_prefix=settings.API_PREFIX,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/departments", response_model=list[DepartmentManageItem])
def read_admin_departments(
    response: Response,
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[DepartmentManageItem]:
    _no_store(response)
    return list_admin_departments(db)


@router.post(
    "/departments",
    response_model=DepartmentManageItem,
    status_code=status.HTTP_201_CREATED,
)
def post_admin_department(
    payload: DepartmentCreateRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
) -> DepartmentManageItem:
    _no_store(response)
    try:
        return create_department(db, admin_user=admin_user, payload=payload)
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.patch("/departments/{department_id}", response_model=DepartmentManageItem)
def patch_admin_department(
    department_id: uuid.UUID,
    payload: DepartmentUpdateRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
) -> DepartmentManageItem:
    _no_store(response)
    try:
        return update_department(
            db, department_id=department_id, admin_user=admin_user, payload=payload
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/categories", response_model=list[CategoryManageItem])
def read_admin_categories(
    response: Response,
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[CategoryManageItem]:
    _no_store(response)
    return list_admin_categories(db)


@router.post(
    "/categories",
    response_model=CategoryManageItem,
    status_code=status.HTTP_201_CREATED,
)
def post_admin_category(
    payload: CategoryCreateRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
) -> CategoryManageItem:
    _no_store(response)
    try:
        return create_category(db, admin_user=admin_user, payload=payload)
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.patch("/categories/{category_id}", response_model=CategoryManageItem)
def patch_admin_category(
    category_id: uuid.UUID,
    payload: CategoryUpdateRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
) -> CategoryManageItem:
    _no_store(response)
    try:
        return update_category(
            db, category_id=category_id, admin_user=admin_user, payload=payload
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/workers", response_model=list[FieldWorkerManageItem])
def read_admin_workers(
    response: Response,
    department_id: uuid.UUID | None = Query(default=None),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[FieldWorkerManageItem]:
    _no_store(response)
    return list_field_workers(db, department_id=department_id)


@router.post(
    "/workers",
    response_model=FieldWorkerManageItem,
    status_code=status.HTTP_201_CREATED,
)
def post_admin_worker(
    payload: FieldWorkerProvisionRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
) -> FieldWorkerManageItem:
    _no_store(response)
    try:
        return provision_field_worker_account(
            db, admin_user=admin_user, payload=payload
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.patch("/workers/{worker_id}", response_model=FieldWorkerManageItem)
def patch_admin_worker(
    worker_id: uuid.UUID,
    payload: FieldWorkerUpdateRequest,
    response: Response,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
) -> FieldWorkerManageItem:
    _no_store(response)
    try:
        return update_field_worker_account(
            db, worker_id=worker_id, admin_user=admin_user, payload=payload
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
