"""Private local attachments are never served from a public static directory."""
from pathlib import Path
import re
from uuid import UUID

from app.config import settings


def media_path(owner_id: UUID, asset_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}\.(png|jpeg|jpg|webp|gif)", asset_id):
        raise ValueError("Invalid local asset identifier")
    root = Path(settings.PRIVATE_DATA_DIR).resolve()
    target = (root / str(owner_id) / asset_id).resolve()
    if not target.is_relative_to(root / str(owner_id)):
        raise ValueError("Invalid local media path")
    return target
