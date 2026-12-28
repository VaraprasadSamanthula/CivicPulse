"""Phase 4 routes: categories, citizen dashboard, complaints, photos, duplicates, nearby, support."""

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
    require_authenticated_user,
    require_roles,
    require_session_csrf,
    require_session_csrf_bodyless,
    require_session_csrf_multipart,
)
from app.core.config import Settings, get_settings
from app.core.rate_limit import api_rate_limiter, enforce_rate_limit, resolve_client_ip
from app.db.session import get_db
from app.models.complaint import Complaint
from app.models.complaint_image import ComplaintImage
from app.models.enums import ComplaintStatus, ImagePurpose, UserRole
from app.models.user import User
from app.schemas.complaints import (
    CategoryRead,
    CategorySuggestionItemRead,
    CategorySuggestionRequest,
    CategorySuggestionResponse,
    CitizenDashboardResponse,
    ComplaintCreateRequest,
    ComplaintDetailRead,
    ComplaintImageRead,
    ComplaintListResponse,
    DuplicateSuggestionsRequest,
    DuplicateSuggestionsResponse,
    FeedbackCreateRequest,
    FeedbackRead,
    NearbyCommunityResponse,
    ReopenRequestCreate,
    ReopenRequestRead,
    SupportActionResponse,
    SupportedIssueItemRead,
)
from app.services.category_classifier import suggest_complaint_categories
from app.services.complaints import (
    DomainError,
    add_complaint_support,
    create_complaint,
    find_duplicate_suggestions,
    get_citizen_dashboard,
    get_owned_complaint_detail,
    get_owned_complaint_image_record,
    list_active_categories,
    list_citizen_complaints,
    list_nearby_community_issues,
    list_supported_issues,
    remove_complaint_support,
    request_complaint_reopen,
    submit_complaint_feedback,
)
from app.services.image_upload import (
    stream_private_image,
    upload_and_record_complaint_image,
)
from app.services.storage import (
    SupabaseStorageClient,
    get_storage_client,
)

router = APIRouter(tags=["Citizen Complaints & Community"])


def _apply_no_store_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


def _enforce_rate_limit(
    *,
    bucket_key: str,
    max_attempts: int,
    window_seconds: int,
    detail: str,
) -> None:
    enforce_rate_limit(
        api_rate_limiter,
        bucket_key=bucket_key,
        max_attempts=max_attempts,
        window_seconds=window_seconds,
        detail=detail,
    )


def get_storage_dependency(
    settings: Settings = Depends(get_settings),
) -> SupabaseStorageClient:
    """FastAPI dependency returning the private Supabase Storage client."""
    return get_storage_client(settings)


@router.get(
    "/categories",
    response_model=list[CategoryRead],
    summary="List active civic issue categories",
)
def get_categories(
    response: Response,
    _user: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
) -> list[CategoryRead]:
    _apply_no_store_headers(response)
    return list_active_categories(db)


@router.get(
    "/citizen/dashboard",
    response_model=CitizenDashboardResponse,
    summary="Citizen dashboard summary metrics and recent activity",
)
def read_citizen_dashboard(
    response: Response,
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    db: Session = Depends(get_db),
) -> CitizenDashboardResponse:
    _apply_no_store_headers(response)
    return get_citizen_dashboard(db, current_user=current_user)


@router.get(
    "/citizen/supported",
    response_model=list[SupportedIssueItemRead],
    summary="List community issues supported by the authenticated citizen",
)
def read_citizen_supported_issues(
    response: Response,
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    db: Session = Depends(get_db),
) -> list[SupportedIssueItemRead]:
    _apply_no_store_headers(response)
    return list_supported_issues(db, current_user=current_user)


@router.post(
    "/complaints/category-suggestions",
    response_model=CategorySuggestionResponse,
    summary="Advisory English/Telugu category suggestions from draft title and description",
)
def post_category_suggestions(
    payload: CategorySuggestionRequest,
    response: Response,
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CategorySuggestionResponse:
    _apply_no_store_headers(response)
    _enforce_rate_limit(
        bucket_key=f"cat_suggest:{current_user.id}",
        max_attempts=settings.GEOSPATIAL_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.GEOSPATIAL_RATE_LIMIT_WINDOW_SECONDS,
        detail="Too many category suggestion requests. Please wait a moment and try again.",
    )
    result = suggest_complaint_categories(
        db,
        title=payload.title,
        description=payload.description,
    )
    return CategorySuggestionResponse(
        suggestions=[
            CategorySuggestionItemRead(
                category_id=item.category_id,
                category_name=item.category_name,
                category_name_te=item.category_name_te,
                department_id=item.department_id,
                department_name=item.department_name,
                confidence=item.confidence,
                confidence_band=item.confidence_band,
                matched_signals=item.matched_signals,
                explanation=item.explanation,
                explanation_te=item.explanation_te,
            )
            for item in result.suggestions
        ],
        top_category_id=result.top_category_id,
        is_uncertain=result.is_uncertain,
        status_message=result.status_message,
        status_message_te=result.status_message_te,
        model_version=result.model_version,
    )


@router.post(
    "/complaints/duplicate-suggestions",
    response_model=DuplicateSuggestionsResponse,
    summary="Search nearby community-visible issues before complaint submission",
)
def post_duplicate_suggestions(
    payload: DuplicateSuggestionsRequest,
    response: Response,
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DuplicateSuggestionsResponse:
    _apply_no_store_headers(response)
    _enforce_rate_limit(
        bucket_key=f"dup_search:{current_user.id}",
        max_attempts=settings.GEOSPATIAL_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.GEOSPATIAL_RATE_LIMIT_WINDOW_SECONDS,
        detail="Too many duplicate search requests. Please wait a moment and try again.",
    )
    return find_duplicate_suggestions(
        db,
        current_user=current_user,
        payload=payload,
        settings=settings,
    )


@router.post(
    "/complaints",
    response_model=ComplaintDetailRead,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a new civic complaint",
)
def post_complaint(
    payload: ComplaintCreateRequest,
    response: Response,
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ComplaintDetailRead:
    _apply_no_store_headers(response)
    _enforce_rate_limit(
        bucket_key=f"complaint_submit:{current_user.id}",
        max_attempts=settings.COMPLAINT_SUBMIT_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.COMPLAINT_SUBMIT_RATE_LIMIT_WINDOW_SECONDS,
        detail="Too many complaint submissions. Please try again later.",
    )
    try:
        detail, created_new = create_complaint(
            db,
            current_user=current_user,
            payload=payload,
            api_prefix=settings.API_PREFIX,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if not created_new:
        response.status_code = status.HTTP_200_OK
    return detail


@router.get(
    "/complaints",
    response_model=ComplaintListResponse,
    summary="List complaints submitted by the authenticated citizen",
)
def get_complaints(
    response: Response,
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    db: Session = Depends(get_db),
    search: str | None = Query(default=None, max_length=120),
    category_id: uuid.UUID | None = Query(default=None),
    status_filter: ComplaintStatus | None = Query(default=None, alias="status"),
    sort: str = Query(default="newest", pattern="^(newest|oldest|updated)$"),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=10, ge=1, le=50),
) -> ComplaintListResponse:
    _apply_no_store_headers(response)
    return list_citizen_complaints(
        db,
        current_user=current_user,
        search=search,
        category_id=category_id,
        status_filter=status_filter,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/complaints/{complaint_id}",
    response_model=ComplaintDetailRead,
    summary="Retrieve details and timeline for a citizen's own complaint",
)
def get_complaint_detail(
    complaint_id: uuid.UUID,
    response: Response,
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ComplaintDetailRead:
    _apply_no_store_headers(response)
    try:
        return get_owned_complaint_detail(
            db,
            complaint_id=complaint_id,
            current_user=current_user,
            api_prefix=settings.API_PREFIX,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post(
    "/complaints/{complaint_id}/images",
    response_model=ComplaintImageRead,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and sanitize evidence photo for an owned complaint",
)
async def upload_complaint_image(
    complaint_id: uuid.UUID,
    request: Request,
    response: Response,
    file: Annotated[UploadFile, File(...)],
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    _csrf: object = Depends(require_session_csrf_multipart),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    storage: SupabaseStorageClient = Depends(get_storage_dependency),
) -> ComplaintImageRead:
    _apply_no_store_headers(response)
    _enforce_rate_limit(
        bucket_key=f"img_upload:{current_user.id}:{resolve_client_ip(request, settings)}",
        max_attempts=settings.IMAGE_UPLOAD_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.IMAGE_UPLOAD_RATE_LIMIT_WINDOW_SECONDS,
        detail="Too many image upload requests. Please try again later.",
    )
    complaint = db.execute(
        select(Complaint).where(
            Complaint.id == complaint_id,
            Complaint.citizen_id == current_user.id,
        )
    ).scalar_one_or_none()
    if complaint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")

    existing_count = int(
        db.execute(
            select(func.count(ComplaintImage.id)).where(
                ComplaintImage.complaint_id == complaint.id,
                ComplaintImage.purpose == ImagePurpose.REPORTED_EVIDENCE.value,
            )
        ).scalar_one()
    )
    allowed_max = (
        settings.MAX_IMAGES_PER_COMPLAINT + 2
        if complaint.status in {ComplaintStatus.RESOLVED.value, ComplaintStatus.REOPENED.value}
        else settings.MAX_IMAGES_PER_COMPLAINT
    )
    if existing_count >= allowed_max:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum {allowed_max} images allowed per complaint.",
        )

    return await upload_and_record_complaint_image(
        db=db,
        settings=settings,
        storage=storage,
        complaint_id=complaint.id,
        uploader=current_user,
        file=file,
        purpose=ImagePurpose.REPORTED_EVIDENCE,
        is_citizen_visible=True,
        image_url_template="{api_prefix}/complaints/{complaint_id}/images/{image_id}",
    )


@router.get(
    "/complaints/{complaint_id}/images/{image_id}",
    summary="Stream an authorized private complaint image",
)
def get_complaint_image(
    complaint_id: uuid.UUID,
    image_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    db: Session = Depends(get_db),
    storage: SupabaseStorageClient = Depends(get_storage_dependency),
) -> Response:
    try:
        image_record = get_owned_complaint_image_record(
            db,
            complaint_id=complaint_id,
            image_id=image_id,
            current_user=current_user,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return stream_private_image(storage=storage, image_record=image_record)


@router.get(
    "/community/nearby",
    response_model=NearbyCommunityResponse,
    summary="List consented nearby community issues using privacy-safe projections",
)
def get_nearby_community(
    response: Response,
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    radius_meters: int | None = Query(default=None, ge=100, le=20000),
    category_id: uuid.UUID | None = Query(default=None),
    status_filter: ComplaintStatus | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> NearbyCommunityResponse:
    _apply_no_store_headers(response)
    _enforce_rate_limit(
        bucket_key=f"nearby_search:{current_user.id}",
        max_attempts=settings.GEOSPATIAL_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.GEOSPATIAL_RATE_LIMIT_WINDOW_SECONDS,
        detail="Too many nearby search requests. Please wait a moment and try again.",
    )
    effective_radius = min(
        radius_meters or settings.NEARBY_DEFAULT_RADIUS_METERS,
        settings.NEARBY_MAX_RADIUS_METERS,
    )
    return list_nearby_community_issues(
        db,
        current_user=current_user,
        latitude=latitude,
        longitude=longitude,
        radius_meters=effective_radius,
        category_id=category_id,
        status_filter=status_filter,
    )


@router.post(
    "/complaints/{complaint_id}/support",
    response_model=SupportActionResponse,
    summary="Endorse a community-visible unresolved complaint",
)
def post_complaint_support(
    complaint_id: uuid.UUID,
    response: Response,
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
) -> SupportActionResponse:
    _apply_no_store_headers(response)
    try:
        return add_complaint_support(
            db,
            complaint_id=complaint_id,
            current_user=current_user,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.delete(
    "/complaints/{complaint_id}/support",
    response_model=SupportActionResponse,
    summary="Withdraw endorsement from a complaint",
)
def delete_complaint_support(
    complaint_id: uuid.UUID,
    response: Response,
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    _csrf: object = Depends(require_session_csrf_bodyless),
    db: Session = Depends(get_db),
) -> SupportActionResponse:
    _apply_no_store_headers(response)
    try:
        return remove_complaint_support(
            db,
            complaint_id=complaint_id,
            current_user=current_user,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post(
    "/complaints/{complaint_id}/feedback",
    response_model=FeedbackRead,
    status_code=status.HTTP_201_CREATED,
    summary="Submit satisfaction feedback for a resolved complaint cycle",
)
def post_complaint_feedback(
    complaint_id: uuid.UUID,
    payload: FeedbackCreateRequest,
    response: Response,
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
) -> FeedbackRead:
    _apply_no_store_headers(response)
    try:
        return submit_complaint_feedback(
            db,
            complaint_id=complaint_id,
            current_user=current_user,
            payload=payload,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post(
    "/complaints/{complaint_id}/reopen-request",
    response_model=ReopenRequestRead,
    status_code=status.HTTP_201_CREATED,
    summary="Request reopening of a resolved complaint",
)
def post_complaint_reopen_request(
    complaint_id: uuid.UUID,
    payload: ReopenRequestCreate,
    response: Response,
    current_user: User = Depends(require_roles(UserRole.CITIZEN)),
    _csrf: object = Depends(require_session_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ReopenRequestRead:
    _apply_no_store_headers(response)
    try:
        return request_complaint_reopen(
            db,
            complaint_id=complaint_id,
            current_user=current_user,
            payload=payload,
            settings=settings,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
