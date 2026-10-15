"""Create an isolated test account and import one Day One export atomically.

python -m commands.import_dayone /tmp/journal.zip --email journal-test@example.com
No existing account password or notebook is changed. No AI jobs are queued.
"""
import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import secrets
import shutil
from uuid import uuid4

from fastapi_users.password import PasswordHelper
from sqlalchemy import select

from app.config import settings
from app.database import async_session_maker
from app.dayone_import import convert_entry, read_archive, source_date
from app.models import Attachment, Entry, EntryType, Revision, User, World
from app.private_media import media_path


async def import_journal(archive_path: Path, email: str):
    source, media = read_archive(archive_path)
    digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    async with async_session_maker() as db:
        existing = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if existing:
            previous = existing.preferences.get("dayone_import") or {}
            if previous.get("sha256") == digest:
                return {**previous["summary"], "already_imported": True}
            raise ValueError("The requested account already exists; choose a new test-account email")
        password = secrets.token_urlsafe(24)
        user = User(id=uuid4(), email=email, hashed_password=PasswordHelper().hash(password), is_active=True, is_verified=True, is_superuser=False, preferences={"daily_goal": 300})
        world = World(id=uuid4(), owner_id=user.id, name="Journal", description="Imported from a Day One journal export. Original dates, metadata and photos preserved privately.")
        db.add(user)
        await db.flush()
        db.add(world)
        await db.flush()
        root = (Path(settings.PRIVATE_DATA_DIR).resolve() / str(user.id))
        root.mkdir(parents=True, exist_ok=True)
        entries_map, photo_count = {}, 0
        for original in source["entries"]:
            image_urls, attachments = {}, []
            entry_id = uuid4()
            for photo in sorted(original.get("photos", []), key=lambda item: item.get("orderInEntry", 0)):
                extension, payload = media[photo["identifier"]]
                attachment_id = uuid4()
                asset_id = f"{attachment_id.hex}.{extension}"
                target = media_path(user.id, asset_id)
                target.write_bytes(payload)
                url = f"/api/attachments/{attachment_id}/content"
                image_urls[photo["identifier"]] = url
                attachments.append(Attachment(id=attachment_id, entry_id=entry_id, owner_id=user.id, provider="local", asset_id=asset_id, secure_url=url, caption="Imported journal photo", created_at=source_date(photo.get("date") or original["creationDate"])))
            title, document, text = convert_entry(original, image_urls)
            created = source_date(original["creationDate"])
            modified = source_date(original.get("modifiedDate", original["creationDate"]))
            metadata = {"source": "day_one", "archive_sha256": digest, "imported_at": datetime.now(timezone.utc).isoformat(), **{key: value for key, value in original.items() if key not in {"text", "richText"}}}
            entry = Entry(id=entry_id, owner_id=user.id, world_id=world.id, title=title, entry_type=EntryType.JOURNAL, content=document, plain_text=text, revision_number=1, created_at=created, updated_at=modified, import_metadata=metadata)
            db.add(entry)
            await db.flush()
            db.add(Revision(entry_id=entry.id, number=1, title=title, content=document, plain_text=text, provenance="day_one_import", created_at=created))
            db.add_all(attachments)
            entries_map[original["uuid"]] = str(entry.id)
            photo_count += len(attachments)
        original_copy = root / "original-dayone-export.zip"
        shutil.copyfile(archive_path, original_copy)
        credentials = root / "test-account.txt"
        credentials.write_text(f"Local journal test account\nURL: {settings.FRONTEND_URL.rstrip('/')}/login\nEmail: {email}\nPassword: {password}\nNotebook: Journal\n", encoding="utf-8")
        summary = {"email": email, "user_id": str(user.id), "world_id": str(world.id), "entries": len(entries_map), "photos": photo_count, "date_start": min(item["creationDate"] for item in source["entries"]), "date_end": max(item["creationDate"] for item in source["entries"]), "credentials_file": str(credentials), "source_archive": str(original_copy)}
        user.preferences = {**user.preferences, "dayone_import": {"sha256": digest, "entries": entries_map, "summary": summary}}
        await db.commit()
        (root / "import-report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return {**summary, "already_imported": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(asyncio.run(import_journal(args.archive, args.email)), indent=2))
    except Exception as error:
        # Do not expose journal text, SQL parameters, credentials or provider data.
        print(json.dumps({"imported": False, "error_type": type(error).__name__, "message": "Import stopped. Existing accounts and notebooks were not modified."}))
        raise SystemExit(1)
