"""Server-side image decoding, validation, dimension checks, and EXIF stripping."""

from dataclasses import dataclass
import io

from PIL import Image, ImageOps, UnidentifiedImageError

_ALLOWED_FORMATS: dict[str, tuple[str, str]] = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}


class ImageValidationError(Exception):
    """Raised when an uploaded image fails format, size, or dimension checks."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class SanitizedImage:
    """Clean re-encoded image payload stripped of EXIF and embedded metadata."""

    content: bytes
    content_type: str
    file_size_bytes: int
    width: int
    height: int
    extension: str


def sanitize_uploaded_image(
    raw_bytes: bytes,
    *,
    max_bytes: int,
    max_dimension: int,
) -> SanitizedImage:
    """Validate, decode, orient, strip EXIF/GPS metadata, and re-encode an image."""
    if not raw_bytes:
        raise ImageValidationError("Uploaded image file is empty.", status_code=400)

    if len(raw_bytes) > max_bytes:
        raise ImageValidationError(
            f"Image exceeds maximum allowed size of {max_bytes // 1024} KB.",
            status_code=413,
        )

    previous_max_pixels = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = max_dimension * max_dimension
    try:
        try:
            with Image.open(io.BytesIO(raw_bytes)) as probe:
                detected_format = (probe.format or "").upper()
                if detected_format not in _ALLOWED_FORMATS:
                    raise ImageValidationError(
                        "Unsupported image format. Allowed formats: JPEG, PNG, and WEBP.",
                        status_code=415,
                    )
                probe.verify()
        except ImageValidationError:
            raise
        except Image.DecompressionBombError as exc:
            raise ImageValidationError(
                "Image dimensions exceed safe processing limits.",
                status_code=413,
            ) from exc
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise ImageValidationError(
                "Uploaded file could not be decoded as a valid image.",
                status_code=400,
            ) from exc

        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                oriented = ImageOps.exif_transpose(img)
                width, height = oriented.size
                if width <= 0 or height <= 0:
                    raise ImageValidationError(
                        "Image has invalid zero dimensions.",
                        status_code=400,
                    )
                if width > max_dimension or height > max_dimension:
                    raise ImageValidationError(
                        f"Image dimensions ({width}x{height}) exceed {max_dimension}px limit.",
                        status_code=400,
                    )

                content_type, extension = _ALLOWED_FORMATS[detected_format]
                output_buffer = io.BytesIO()

                if detected_format == "JPEG":
                    clean = oriented.convert("RGB")
                    clean.save(output_buffer, format="JPEG", quality=85, optimize=True)
                elif detected_format == "PNG":
                    target_mode = "RGBA" if oriented.mode in {"RGBA", "LA", "P"} else "RGB"
                    clean = oriented.convert(target_mode)
                    clean.save(output_buffer, format="PNG", optimize=True)
                else:
                    target_mode = "RGBA" if oriented.mode in {"RGBA", "LA", "P"} else "RGB"
                    clean = oriented.convert(target_mode)
                    clean.save(output_buffer, format="WEBP", quality=85, method=4)

                sanitized_bytes = output_buffer.getvalue()
        except ImageValidationError:
            raise
        except (Image.DecompressionBombError, MemoryError) as exc:
            raise ImageValidationError(
                "Image exceeds safe memory or pixel limits.",
                status_code=413,
            ) from exc
        except (OSError, ValueError) as exc:
            raise ImageValidationError(
                "Failed to sanitize uploaded image.",
                status_code=400,
            ) from exc
    finally:
        Image.MAX_IMAGE_PIXELS = previous_max_pixels

    if len(sanitized_bytes) > max_bytes:
        raise ImageValidationError(
            f"Processed image exceeds maximum allowed size of {max_bytes // 1024} KB.",
            status_code=413,
        )

    return SanitizedImage(
        content=sanitized_bytes,
        content_type=content_type,
        file_size_bytes=len(sanitized_bytes),
        width=width,
        height=height,
        extension=extension,
    )
