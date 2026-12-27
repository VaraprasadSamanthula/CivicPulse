"""Field worker portal routes: assigned tasks, work progress, resolution photos, and submission."""

from typing import Annotated
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies.auth import (
    require_roles,
    require_session_csrf,
    require_session_csrf_multipart,
)
from app.api.routes.complaints import get_storage_dependency
from app.core.config import Settings, get_settings
from app.core.rate_limit import api_rate_limiter, enforce_rate_limit, resolve_client_ip
from app.db.session import get_db
from app.models.complaint_image import ComplaintImage
from app.models.enums import ImagePurpose, UserRole
from app.models.user import User
from app.schemas.complaints import ComplaintImageRead
from app.schemas.phase5 import (
    WorkerDashboardResponse,
    WorkerStartRequest,
    WorkerSubmitResolutionRequest,
    WorkerTaskDetailRead,
    WorkerTaskSummaryRead,
)
from app.services.complaints import DomainError
from app.services.image_upload import (
    stream_private_image,
    upload_and_record_complaint_image,
)
from app.services.storage import SupabaseStorageClient
from app.services.worker import (
    get_worker_active_complaint_for_upload,
    get_worker_dashboard,
    get_worker_task_detail,
    get_worker_task_image_record,
    list_worker_tasks,
    start_worker_task,
    submit_worker_resolution,
)

router = APIRouter(prefix="/worker", tags=["Field Worker Portal"])


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


@router.get("/dashboard", response_model=WorkerDashboardResponse)
def read_worker_dashboard(
    response: Response,
    current_worker: User = Depends(require_roles(UserRole.FIELD_WORKER)),
    db: Session = Depends(get_db),
) -> WorkerDashboardResponse:
    _no_store(response)
    return get_worker_dashboard(db, current_worker=current_worker)


@router.get("/tasks", response_model=list[WorkerTaskSummaryRead])
def read_worker_tasks(
    response: Response,
    include_history: bool = Query(default=False),
    current_worker: User = Depends(require_roles(UserRole.FIELD_WORKER)),
    db: Session = Depends(get_db),
) -> list[WorkerTaskSummaryRead]:
    _no_store(response)
    return list_worker_tasks(
        db, current_worker=current_worker, include_history=include_history
    )


@router.get("/tasks/{complaint_id}", response_model=WorkerTaskDetailRead)
def read_worker_task_detail(
    complaint_id: uuid.UUID,
    response: Response,
    current_worker: User = Depends(require_roles(UserRole.FIELD_WORKER)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkerTaskDetailRead:
    _no_store(response)
    try:
        return get_worker_task_detail(
            db,
            complaint_id=complaint_id,
            current_worker=current_worker,
            api_prefix=settings.API_PREFIX,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/tasks/{complaint_id}/images/{image_id}")
def read_worker_task_image(
    complaint_id: uuid.UUID,
    image_id: uuid.UUID,
    current_worker: User = Depends(require_roles(UserRole.FIELD_WORKER)),
    db: Session = Depends(get_db),
    storage: SupabaseStorageClient = Depends(get_storage_dependency),
) -> Response:
    try:
        record = get_worker_task_image_record(
            db,
            complaint_id=complaint_id,
            image_id=image_id,
            current_worker=current_worker,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return stream_private_image(storage=storage, image_record=record)


@router.post("/tasks/{complaint_id}/start", response_model=WorkerTaskDetailRead)
def post_worker_start_task(
    complaint_id: uuid.UUID,
    payload: WorkerStartRequest,
    response: Response,
    current_worker: User = Depends(require_roles(UserRole.FIELD_WORKER)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkerTaskDetailRead:
    _no_store(response)
    try:
        return start_worker_task(
            db,
            complaint_id=complaint_id,
            current_worker=current_worker,
            payload=payload,
            api_prefix=settings.API_PREFIX,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post(
    "/tasks/{complaint_id}/images",
    response_model=ComplaintImageRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_worker_resolution_image(
    complaint_id: uuid.UUID,
    request: Request,
    response: Response,
    file: Annotated[UploadFile, File(...)],
    current_worker: User = Depends(require_roles(UserRole.FIELD_WORKER)),
    _csrf: object = Depends(require_session_csrf_multipart),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    storage: SupabaseStorageClient = Depends(get_storage_dependency),
) -> ComplaintImageRead:
    _no_store(response)
    enforce_rate_limit(
        api_rate_limiter,
        bucket_key=f"worker_img_upload:{current_worker.id}:{resolve_client_ip(request, settings)}",
        max_attempts=settings.IMAGE_UPLOAD_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.IMAGE_UPLOAD_RATE_LIMIT_WINDOW_SECONDS,
        detail="Too many image upload requests. Please try again later.",
    )
    try:
        complaint = get_worker_active_complaint_for_upload(
            db, complaint_id=complaint_id, current_worker=current_worker
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    existing_unlinked = int(
        db.execute(
            select(func.count(ComplaintImage.id)).where(
                ComplaintImage.complaint_id == complaint.id,
                ComplaintImage.purpose == ImagePurpose.RESOLUTION_EVIDENCE.value,
                ComplaintImage.resolution_submission_id.is_(None),
            )
        ).scalar_one()
    )
    if existing_unlinked >= settings.MAX_IMAGES_PER_COMPLAINT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum {settings.MAX_IMAGES_PER_COMPLAINT} resolution photos allowed per submission attempt.",
        )

    return await upload_and_record_complaint_image(
        db=db,
        settings=settings,
        storage=storage,
        complaint_id=complaint.id,
        uploader=current_worker,
        file=file,
        purpose=ImagePurpose.RESOLUTION_EVIDENCE,
        is_citizen_visible=False,
        image_url_template="{api_prefix}/worker/tasks/{complaint_id}/images/{image_id}",
    )


@router.post("/tasks/{complaint_id}/submit-resolution", response_model=WorkerTaskDetailRead)
def post_worker_submit_resolution(
    complaint_id: uuid.UUID,
    payload: WorkerSubmitResolutionRequest,
    response: Response,
    current_worker: User = Depends(require_roles(UserRole.FIELD_WORKER)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkerTaskDetailRead:
    _no_store(response)
    try:
        return submit_worker_resolution(
            db,
            complaint_id=complaint_id,
            current_worker=current_worker,
            payload=payload,
            api_prefix=settings.API_PREFIX,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
