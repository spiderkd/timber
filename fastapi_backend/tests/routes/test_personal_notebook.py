import pytest

from tests.routes.test_notebook import auth_headers


@pytest.mark.asyncio
async def test_revision_conflicts_restore_and_activity(test_client):
    headers = await auth_headers(test_client, "revisions@example.com")
    world = (await test_client.post("/api/worlds", headers=headers, json={"name": "Revision world"})).json()
    entry = (await test_client.post(f"/api/worlds/{world['id']}/entries", headers=headers, json={"title": "First", "plain_text": "one two"})).json()
    path = f"/api/entries/{entry['id']}"
    payload = {"title": "Second", "plain_text": "one two three four", "expected_revision": 1}
    saved = await test_client.patch(path, headers=headers, json=payload)
    assert saved.status_code == 200
    assert saved.json()["revision_number"] == 2
    assert (await test_client.patch(path, headers=headers, json=payload)).status_code == 409
    unchanged = await test_client.patch(path, headers=headers, json={**payload, "expected_revision": 2})
    assert unchanged.json()["revision_number"] == 2
    assert (await test_client.patch(path, headers=headers, json={"title": None})).status_code == 422
    restored = await test_client.post(f"{path}/revisions/1/restore", headers=headers, json={"expected_revision": 2})
    assert restored.status_code == 200
    assert restored.json()["title"] == "First"
    assert restored.json()["revision_number"] == 3
    revisions = (await test_client.get(f"{path}/revisions", headers=headers)).json()
    assert [revision["number"] for revision in revisions] == [3, 2, 1]
    assert revisions[0]["provenance"] == "restore"
    activity = (await test_client.get(f"/api/worlds/{world['id']}/activity?offset_minutes=330", headers=headers)).json()
    assert sum(day["words"] for day in activity) == 4
    goal = await test_client.put("/api/writing-goal", headers=headers, json={"daily_goal": 700})
    assert goal.status_code == 200
    assert (await test_client.get("/api/writing-goal", headers=headers)).json()["daily_goal"] == 700


def linked_content(target):
    return {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "A target", "marks": [{"type": "link", "attrs": {"href": f"entry:{target}"}}]}]}]}


@pytest.mark.asyncio
async def test_content_links_sync_and_world_boundaries(test_client):
    headers = await auth_headers(test_client, "links@example.com")
    world = (await test_client.post("/api/worlds", headers=headers, json={"name": "Links"})).json()
    other = (await test_client.post("/api/worlds", headers=headers, json={"name": "Other"})).json()
    target = (await test_client.post(f"/api/worlds/{world['id']}/entries", headers=headers, json={"title": "Target"})).json()
    foreign = (await test_client.post(f"/api/worlds/{other['id']}/entries", headers=headers, json={"title": "Foreign"})).json()
    source = (await test_client.post(f"/api/worlds/{world['id']}/entries", headers=headers, json={"title": "Source", "content": linked_content(target["id"])})).json()
    path = f"/api/entries/{source['id']}"
    assert len((await test_client.get(f"{path}/links", headers=headers)).json()) == 1
    rejected = await test_client.patch(path, headers=headers, json={"expected_revision": 1, "content": linked_content(foreign["id"])})
    assert rejected.status_code == 422
    assert (await test_client.get(path, headers=headers)).json()["revision_number"] == 1
    removed = await test_client.patch(path, headers=headers, json={"expected_revision": 1, "content": {"type": "doc", "content": [{"type": "paragraph"}]}})
    assert removed.status_code == 200
    assert (await test_client.get(f"{path}/links", headers=headers)).json() == []
    assert (await test_client.get(f"/api/entries/{target['id']}/backlinks", headers=headers)).json() == []


@pytest.mark.asyncio
async def test_attachments_export_and_archive_are_owner_scoped(test_client):
    owner = await auth_headers(test_client, "assets@example.com")
    stranger = await auth_headers(test_client, "assets-stranger@example.com")
    world = (await test_client.post("/api/worlds", headers=owner, json={"name": "Images"})).json()
    entry = (await test_client.post(f"/api/worlds/{world['id']}/entries", headers=owner, json={"title": "Image note"})).json()
    path = f"/api/entries/{entry['id']}"
    asset = {"secure_url": "https://example.com/image.jpg", "caption": "Map", "source_url": "https://example.com/source"}
    assert (await test_client.post(f"{path}/attachments", headers=stranger, json=asset)).status_code == 404
    response = await test_client.post(f"{path}/attachments", headers=owner, json=asset)
    assert response.status_code == 201
    attachment = response.json()
    assert (await test_client.get(f"{path}/revisions", headers=stranger)).status_code == 404
    assert (await test_client.post(f"{path}/revisions/1/restore", headers=stranger, json={"expected_revision": 1})).status_code == 404
    assert (await test_client.delete(f"{path}/attachments/{attachment['id']}", headers=stranger)).status_code == 404
    exported = (await test_client.get(f"/api/worlds/{world['id']}/export", headers=owner)).json()
    assert exported["attachments"][0]["caption"] == "Map"
    assert exported["revisions"][0]["entry_id"] == entry["id"]
    archived = await test_client.patch(path, headers=owner, json={"is_archived": True, "expected_revision": 1})
    assert archived.status_code == 200
    assert (await test_client.get(f"/api/worlds/{world['id']}/entries", headers=owner)).json() == []
    exported = (await test_client.get(f"/api/worlds/{world['id']}/export", headers=owner)).json()
    assert exported["entries"][0]["is_archived"] is True
    assert (await test_client.delete(f"{path}/attachments/{attachment['id']}", headers=owner)).status_code == 204
    assert (await test_client.get(f"{path}/attachments", headers=owner)).json() == []


@pytest.mark.asyncio
async def test_image_upload_requires_authentication(test_client):
    assert (await test_client.post("/api/entries/00000000-0000-0000-0000-000000000001/images", files={"file": ("image.png", b"test", "image/png")})).status_code == 401
