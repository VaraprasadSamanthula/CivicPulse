"""Private Supabase Storage REST client for backend-only complaint image operations."""

from typing import Any
from urllib.parse import quote

import httpx

from app.core.config import Settings


class StorageNotConfiguredError(Exception):
    """Raised when private Supabase Storage credentials are not configured."""


class StorageOperationError(Exception):
    """Raised when a Supabase Storage HTTP call fails unexpectedly."""


def _is_modern_secret_key(key: str, configured_as_modern: bool) -> bool:
    """Return True when the credential is a modern opaque Supabase secret key (not a JWT)."""
    if key.startswith("sb_secret_"):
        return True
    if configured_as_modern and not key.startswith("eyJ"):
        return True
    return False


class SupabaseStorageClient:
    """Backend-only client wrapping Supabase Storage REST endpoints."""

    def __init__(
        self,
        settings: Settings,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = settings.SUPABASE_URL.strip().rstrip("/")
        modern_key = settings.SUPABASE_SECRET_KEY.strip()
        legacy_key = settings.SUPABASE_SERVICE_ROLE_KEY.strip()
        self._api_key = modern_key or legacy_key
        self._use_modern_header_only = (
            _is_modern_secret_key(self._api_key, configured_as_modern=bool(modern_key))
            if self._api_key
            else False
        )
        self._bucket = settings.SUPABASE_STORAGE_BUCKET.strip()
        self._timeout = settings.SUPABASE_STORAGE_TIMEOUT_SECONDS
        self._transport = transport

    def is_configured(self) -> bool:
        """Return whether storage URL, backend secret key, and bucket are configured."""
        return bool(self._base_url and self._api_key and self._bucket)

    def _require_configured(self) -> None:
        if not self.is_configured():
            raise StorageNotConfiguredError(
                "Private image storage is not configured on this server."
            )

    def _auth_headers(self) -> dict[str, str]:
        # Modern sb_secret_* keys are not JWTs and must use `apikey` only.
        if self._use_modern_header_only:
            return {"apikey": self._api_key}
        return {
            "Authorization": f"Bearer {self._api_key}",
            "apikey": self._api_key,
        }

    def _encoded_path(self, object_path: str) -> str:
        clean_path = object_path.lstrip("/")
        return quote(clean_path, safe="/")

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self._base_url,
            timeout=float(self._timeout),
            transport=self._transport,
        )

    def get_bucket_metadata(self) -> dict[str, Any]:
        """Fetch bucket metadata (e.g., public/private flag) using backend credentials."""
        self._require_configured()
        url = f"/storage/v1/bucket/{quote(self._bucket, safe='')}"
        try:
            with self._client() as client:
                response = client.get(url, headers=self._auth_headers())
        except httpx.HTTPError as exc:
            raise StorageOperationError(
                "Could not reach private image storage service."
            ) from exc

        if response.status_code != 200:
            raise StorageOperationError(
                f"Private storage bucket lookup failed with status {response.status_code}."
            )
        data = response.json()
        if not isinstance(data, dict):
            raise StorageOperationError("Unexpected storage bucket metadata payload.")
        return data

    def upload_object(
        self,
        *,
        object_path: str,
        content: bytes,
        content_type: str,
    ) -> None:
        """Upload sanitized binary image bytes to the private Supabase bucket."""
        self._require_configured()
        headers = {
            **self._auth_headers(),
            "Content-Type": content_type,
            "x-upsert": "false",
        }
        url = f"/storage/v1/object/{quote(self._bucket, safe='')}/{self._encoded_path(object_path)}"
        try:
            with self._client() as client:
                response = client.post(url, headers=headers, content=content)
        except httpx.HTTPError as exc:
            raise StorageOperationError(
                "Could not reach private image storage service."
            ) from exc

        if response.status_code not in {200, 201}:
            raise StorageOperationError(
                f"Private storage upload failed with status {response.status_code}."
            )

    def download_object(self, object_path: str) -> tuple[bytes, str]:
        """Retrieve private image bytes using backend storage authorization."""
        self._require_configured()
        url = f"/storage/v1/object/authenticated/{quote(self._bucket, safe='')}/{self._encoded_path(object_path)}"
        try:
            with self._client() as client:
                response = client.get(url, headers=self._auth_headers())
        except httpx.HTTPError as exc:
            raise StorageOperationError(
                "Could not reach private image storage service."
            ) from exc

        if response.status_code == 404 or (
            response.status_code == 400 and "not_found" in response.text.lower()
        ):
            raise FileNotFoundError("Stored complaint image was not found.")
        if response.status_code != 200:
            raise StorageOperationError(
                f"Private storage download failed with status {response.status_code}."
            )

        content_type = response.headers.get("content-type", "application/octet-stream")
        return response.content, content_type

    def delete_object(self, object_path: str) -> None:
        """Best-effort object deletion for orphaned upload rollback cleanup."""
        self._require_configured()
        url = f"/storage/v1/object/{quote(self._bucket, safe='')}"
        try:
            with self._client() as client:
                response = client.request(
                    "DELETE",
                    url,
                    headers={
                        **self._auth_headers(),
                        "Content-Type": "application/json",
                    },
                    json={"prefixes": [object_path.lstrip("/")]},
                )
        except httpx.HTTPError as exc:
            raise StorageOperationError(
                "Could not reach private image storage service for cleanup."
            ) from exc

        if response.status_code not in {200, 204, 404}:
            raise StorageOperationError(
                f"Private storage cleanup failed with status {response.status_code}."
            )


def get_storage_client(settings: Settings) -> SupabaseStorageClient:
    """Factory returning a configured SupabaseStorageClient instance."""
    return SupabaseStorageClient(settings=settings)
