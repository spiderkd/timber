import hashlib
import json
from zipfile import ZipFile

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.config import settings
from app.dayone_import import read_archive
from app.models import Entry, WorkflowRun
from commands import import_dayone
from tests.routes.test_notebook import auth_headers


def make_export(tmp_path):
    image = b"\x89PNG\r\n\x1a\n" + b"private-test-image"
    digest = hashlib.md5(image, usedforsecurity=False).hexdigest()
    entry = {"uuid": "A" * 32, "creationDate": "2026-09-01T07:02:00Z", "modifiedDate": "2026-10-09T13:47:36Z", "timeZone": "Asia/Calcutta", "tags": ["Example"], "starred": True, "isPinned": False, "text": "# My journal\nA private paragraph.\n![](dayone-moment://photo)", "richText": json.dumps({"contents": [{"text": "My journal\n", "attributes": {"line": {"header": 1}}}, {"text": "A private paragraph.\n", "attributes": {"italic": True}}, {"embeddedObjects": [{"type": "photo", "identifier": "photo"}]}]}), "photos": [{"identifier": "photo", "md5": digest, "type": "png", "date": "2026-09-01T07:02:00Z", "orderInEntry": 0}]}
    path = tmp_path / "journal.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr("Journal.json", json.dumps({"metadata": {}, "entries": [entry]}))
        archive.writestr(f"photos/{digest}.png", image)
    return path, entry, image


@pytest.mark.asyncio
async def test_dayone_import_is_private_dated_lossless_and_idempotent(test_client, engine, monkeypatch, tmp_path):
    path, original, image = make_export(tmp_path)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(import_dayone, "async_session_maker", factory)
    monkeypatch.setattr(settings, "PRIVATE_DATA_DIR", str(tmp_path / "private"))
    report = await import_dayone.import_journal(path, "import-test@example.com")
    assert report["entries"] == 1 and report["photos"] == 1
    credentials = __import__("pathlib").Path(report["credentials_file"]).read_text()
    password = credentials.split("Password: ")[1].splitlines()[0]
    login = await test_client.post("/auth/jwt/login", data={"username": report["email"], "password": password})
    assert login.status_code == 200
    owner = {"Authorization": "Bearer " + login.json()["access_token"]}
    stranger = await auth_headers(test_client, "import-other@example.com")
    exported = (await test_client.get(f"/api/worlds/{report['world_id']}/export", headers=owner)).json()
    entry = exported["entries"][0]
    assert entry["entry_type"] == "journal" and entry["import_metadata"]["tags"] == original["tags"]
    assert entry["created_at"].startswith("2026-09-01T07:02:00")
    assert entry["updated_at"].startswith("2026-10-09T13:47:36")
    assert entry["content"]["content"][0]["type"] == "heading"
    assert entry["content"]["content"][1]["content"][0]["marks"] == [{"type": "italic"}]
    photo = exported["attachments"][0]
    assert entry["content"]["content"][-1]["attrs"]["src"] == photo["secure_url"]
    assert exported["revisions"][0]["provenance"] == "day_one_import"
    assert __import__("pathlib").Path(report["source_archive"]).read_bytes() == path.read_bytes()
    endpoint = f"/api/attachments/{photo['id']}/content"
    assert (await test_client.get(endpoint)).status_code == 401
    assert (await test_client.get(endpoint, headers=stranger)).status_code == 404
    response = await test_client.get(endpoint, headers=owner)
    assert response.content == image and response.headers["cache-control"] == "private, no-store"
    again = await import_dayone.import_journal(path, report["email"])
    assert again["already_imported"] and again["world_id"] == report["world_id"]
    async with factory() as db:
        assert len((await db.execute(select(Entry))).scalars().all()) == 1
        assert (await db.execute(select(WorkflowRun))).scalars().all() == []


def test_unsafe_zip_is_rejected_before_extracting(tmp_path):
    path, _, _ = make_export(tmp_path)
    with ZipFile(path, "a") as archive:
        archive.writestr("../outside.txt", "not allowed")
    with pytest.raises(ValueError, match="Unsafe archive"):
        read_archive(path)
