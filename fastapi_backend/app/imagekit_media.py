"""Private ImageKit uploads. Provider secrets and signed delivery URLs stay server-side."""
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from fastapi import HTTPException
from imagekitio import ImageKit

from app.config import settings

MAX_IMAGE_BYTES = 10 * 1024 * 1024


def imagekit_ready() -> bool:
    return bool(settings.IMAGEKIT_PRIVATE_KEY and settings.IMAGEKIT_URL_ENDPOINT)


def owner_folder(owner_id) -> str:
    return f"/{settings.IMAGEKIT_UPLOAD_FOLDER.strip('/')}/{owner_id}/"


def image_type(data: bytes) -> tuple[str, str]:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"
    if data[:6] in {b"GIF87a", b"GIF89a"}:
        return "image/gif", "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", "webp"
    raise HTTPException(422, "Choose a PNG, JPEG, GIF, or WebP image. SVG uploads are not supported.")


async def upload_private_image(data: bytes, owner_id) -> str:
    if not imagekit_ready():
        raise HTTPException(503, "Set IMAGEKIT_PRIVATE_KEY and IMAGEKIT_URL_ENDPOINT in the backend environment to enable uploads.")
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Choose an image up to 10 MB.")
    mime, extension = image_type(data)
    filename = f"{uuid4().hex}.{extension}"
    try:
        async with httpx.AsyncClient(timeout=90, follow_redirects=False) as client:
            response = await client.post("https://upload.imagekit.io/api/v1/files/upload", auth=(settings.IMAGEKIT_PRIVATE_KEY, ""), files={"file": (filename, data, mime)}, data={"fileName": filename, "folder": owner_folder(owner_id), "isPrivateFile": "true", "useUniqueFileName": "false", "overwriteFile": "false", "responseFields": "isPrivateFile"})
    except httpx.HTTPError:
        raise HTTPException(502, "Could not reach ImageKit. Retry the upload.") from None
    if response.status_code in {401, 403}:
        raise HTTPException(503, "ImageKit rejected the private API key. Check IMAGEKIT_PRIVATE_KEY.")
    if response.status_code == 429:
        raise HTTPException(503, "ImageKit quota or rate limit reached. Check your account and retry.")
    if not response.is_success:
        raise HTTPException(502, "ImageKit could not accept this image. Check your account limits and retry.")
    try:
        result = response.json()
        path = result["filePath"]
        if path != owner_folder(owner_id) + filename or len(path) > 300 or not result.get("fileId") or result.get("isPrivateFile") is not True:
            raise ValueError("Unexpected upload metadata")
    except (ValueError, KeyError, TypeError):
        raise HTTPException(502, "ImageKit returned incomplete private-image metadata; the image was not attached.") from None
    return path


def delivery_url(path: str, owner_id) -> str:
    if not imagekit_ready():
        raise HTTPException(503, "ImageKit is not configured.")
    if not path.startswith(owner_folder(owner_id)) or ".." in path or "?" in path or "#" in path:
        raise HTTPException(404, "Image not found")
    endpoint = urlsplit(settings.IMAGEKIT_URL_ENDPOINT)
    # Only the expected ImageKit CDN can receive a signed download request.
    if endpoint.scheme != "https" or endpoint.hostname != "ik.imagekit.io" or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment or endpoint.port not in {None, 443}:
        raise HTTPException(503, "IMAGEKIT_URL_ENDPOINT must be your https://ik.imagekit.io/... endpoint.")
    return ImageKit(private_key=settings.IMAGEKIT_PRIVATE_KEY).helper.build_url(url_endpoint=settings.IMAGEKIT_URL_ENDPOINT.rstrip('/'), src=path, signed=True, expires_in=60)
