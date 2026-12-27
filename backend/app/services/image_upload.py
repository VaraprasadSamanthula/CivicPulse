"""Shared backend-only sanitized image upload and streaming retrieval helpers."""

import uuid

from fastapi import HTTPException, Response, UploadFile, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.complaint_image import ComplaintImage
from app.models.enums import ImagePurpose
from app.models.user import User
from app.schemas.complaints import ComplaintImageRead
from app.services.image_sanitizer import ImageValidationError, sanitize_uploaded_image
from app.services.storage import (
    StorageNotConfiguredError,
    StorageOperationError,
    SupabaseStorageClient,
)


async def upload_and_record_complaint_image(
    *,
    db: Session,
    settings: Settings,
    storage: SupabaseStorageClient,
    complaint_id: uuid.UUID,
    uploader: User,
    file: UploadFile,
    purpose: ImagePurpose,
    is_citizen_visible: bool,
    image_url_template: str,
) -> ComplaintImageRead:
    """Validate, EXIF-strip, upload to private Supabase Storage, and record DB metadata."""
    raw_bytes = await file.read(settings.MAX_IMAGE_UPLOAD_BYTES + 1)
    if len(raw_bytes) > settings.MAX_IMAGE_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Image exceeds maximum allowed size of {settings.MAX_IMAGE_UPLOAD_BYTES // 1024} KB.",
        )

    try:
        sanitized = sanitize_uploaded_image(
            raw_bytes,
            max_bytes=settings.MAX_IMAGE_UPLOAD_BYTES,
            max_dimension=settings.MAX_IMAGE_DIMENSION,
        )
    except ImageValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if not storage.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private photo evidence storage is not configured on this server yet.",
        )

    image_id = uuid.uuid4()
    object_path = f"complaints/{complaint_id}/{image_id}.{sanitized.extension}"

    try:
        storage.upload_object(
            object_path=object_path,
            content=sanitized.content,
            content_type=sanitized.content_type,
        )
    except StorageNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except StorageOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc

    image_record = ComplaintImage(
        id=image_id,
        complaint_id=complaint_id,
        uploaded_by_id=uploader.id,
        storage_path=object_path,
        content_type=sanitized.content_type,
        file_size_bytes=sanitized.file_size_bytes,
        width=sanitized.width,
        height=sanitized.height,
        purpose=purpose.value,
        is_citizen_visible=is_citizen_visible,
    )
    try:
        db.add(image_record)
        db.commit()
        db.refresh(image_record)
    except SQLAlchemyError as exc:
        db.rollback()
        try:
            storage.delete_object(object_path)
        except (StorageNotConfiguredError, StorageOperationError):
            pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save complaint image metadata.",
        ) from exc

    return ComplaintImageRead(
        id=image_record.id,
        complaint_id=image_record.complaint_id,
        content_type=image_record.content_type,
        file_size_bytes=image_record.file_size_bytes,
        width=image_record.width,
        height=image_record.height,
        purpose=ImagePurpose(image_record.purpose),
        image_url=image_url_template.format(
            api_prefix=settings.API_PREFIX,
            complaint_id=complaint_id,
            image_id=image_record.id,
        ),
        created_at=image_record.created_at,
    )


def stream_private_image(
    *,
    storage: SupabaseStorageClient,
    image_record: ComplaintImage,
) -> Response:
    """Download private bytes via backend storage credentials and stream with no-store headers."""
    try:
        content, detected_type = storage.download_object(image_record.storage_path)
    except StorageNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except StorageOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc

    return Response(
        content=content,
        media_type=image_record.content_type or detected_type,
        headers={
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff",
        },
    )
