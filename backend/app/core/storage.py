from datetime import datetime, timedelta, timezone
from pathlib import PurePosixPath
import re
from urllib.parse import quote, urljoin
from uuid import uuid4

import httpx

from app.core.config import get_settings

SIGNED_URL_TTL_SECONDS = 60 * 60
CONTENT_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}
UUID_FILE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(jpg|png|webp)$", re.IGNORECASE)


class StorageError(RuntimeError):
    pass


def validate_image_path(machine_id: int, image_path: str) -> None:
    parts = PurePosixPath(image_path).parts
    if len(parts) != 2 or parts[0] != str(machine_id) or not UUID_FILE.fullmatch(parts[1]):
        raise ValueError("Invalid image path")


def _storage_config() -> tuple[str, dict[str, str], str]:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise StorageError("Supabase Storage is not configured")
    root = settings.supabase_url.rstrip("/") + "/storage/v1/"
    headers = {
        "apikey": settings.supabase_service_role_key,
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
    }
    return root, headers, settings.supabase_storage_bucket


def create_upload_url(machine_id: int, content_type: str) -> dict[str, str]:
    extension = CONTENT_TYPES.get(content_type.lower())
    if extension is None:
        raise ValueError("Only JPEG, PNG, and WebP images are supported")
    image_path = f"{machine_id}/{uuid4()}.{extension}"
    root, headers, bucket = _storage_config()
    endpoint = urljoin(root, f"object/upload/sign/{quote(bucket, safe='')}/{quote(image_path, safe='/')}")
    try:
        response = httpx.post(endpoint, headers=headers, json={}, timeout=15)
        response.raise_for_status()
        body = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise StorageError("Could not create a Supabase signed upload URL") from exc

    signed_url = body.get("signedURL") or body.get("signedUrl") or body.get("url")
    if not signed_url:
        raise StorageError("Supabase did not return a signed upload URL")
    upload_url = signed_url if signed_url.startswith("http") else urljoin(root, signed_url.lstrip("/"))
    if body.get("token") and "token=" not in upload_url:
        separator = "&" if "?" in upload_url else "?"
        upload_url = f"{upload_url}{separator}token={quote(body['token'])}"
    return {"image_path": image_path, "upload_url": upload_url, "token": body.get("token", "")}


def download_image(machine_id: int, image_path: str) -> tuple[bytes, str]:
    validate_image_path(machine_id, image_path)
    root, headers, bucket = _storage_config()
    endpoint = urljoin(root, f"object/{quote(bucket, safe='')}/{quote(image_path, safe='/')}")
    try:
        response = httpx.get(endpoint, headers=headers, timeout=20)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise StorageError("Could not read the uploaded image from Supabase Storage") from exc
    return response.content, response.headers.get("content-type", "image/jpeg").split(";", 1)[0]


def delete_image(image_path: str) -> None:
    root, headers, bucket = _storage_config()
    endpoint = urljoin(root, f"object/{quote(bucket, safe='')}")
    try:
        response = httpx.request(
            "DELETE",
            endpoint,
            headers=headers,
            json={"prefixes": [image_path]},
            timeout=15,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise StorageError("Could not delete the image from Supabase Storage") from exc


def create_read_url(image_path: str) -> dict[str, str]:
    root, headers, bucket = _storage_config()
    endpoint = urljoin(root, f"object/sign/{quote(bucket, safe='')}/{quote(image_path, safe='/')}")
    try:
        response = httpx.post(endpoint, headers=headers, json={"expiresIn": SIGNED_URL_TTL_SECONDS}, timeout=15)
        response.raise_for_status()
        body = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise StorageError("Could not create a Supabase signed image URL") from exc
    signed_url = body.get("signedURL") or body.get("signedUrl")
    if not signed_url:
        raise StorageError("Supabase did not return a signed image URL")
    full_url = signed_url if signed_url.startswith("http") else urljoin(root, signed_url.lstrip("/"))
    return {
        "url": full_url,
        "expires_at": (datetime.now(timezone.utc) + timedelta(seconds=SIGNED_URL_TTL_SECONDS)).isoformat(),
    }
