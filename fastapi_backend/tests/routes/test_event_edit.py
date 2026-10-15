import pytest

from tests.routes.test_notebook import auth_headers


@pytest.mark.asyncio
async def test_event_edit_preserves_identity_and_checks_ownership(test_client):
    owner = await auth_headers(test_client, "event-editor@example.com")
    stranger = await auth_headers(test_client, "event-stranger@example.com")
    world = (await test_client.post("/api/worlds", headers=owner, json={"name": "Timeline"})).json()
    other = (await test_client.post("/api/worlds", headers=owner, json={"name": "Other"})).json()
    base = f"/api/worlds/{world['id']}"
    event = (await test_client.post(f"{base}/events", headers=owner, json={"title": "Before", "sort_order": 1})).json()
    path = f"{base}/events/{event['id']}"
    update = {"title": "After", "fictional_date": "Year 2", "sort_order": 4, "description": "Revised"}
    assert (await test_client.put(path, headers=stranger, json=update)).status_code == 404
    assert (await test_client.put(f"/api/worlds/{other['id']}/events/{event['id']}", headers=owner, json=update)).status_code == 404
    saved = await test_client.put(path, headers=owner, json=update)
    assert saved.status_code == 200
    assert saved.json()["id"] == event["id"]
    assert saved.json()["title"] == "After"
    assert saved.json()["sort_order"] == 4
    graph = (await test_client.get(f"{base}/explore", headers=owner)).json()
    assert len(graph["events"]) == 1
    assert graph["events"][0]["description"] == "Revised"
    assert (await test_client.put(path, headers=owner, json={"title": ""})).status_code == 422
    foreign_entry = (await test_client.post(f"/api/worlds/{other['id']}/entries", headers=owner, json={"title": "Wrong world"})).json()
    assert (await test_client.put(path, headers=owner, json={**update, "entry_id": foreign_entry["id"]})).status_code == 422
