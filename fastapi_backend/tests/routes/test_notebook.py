import pytest


async def auth_headers(client, email: str) -> dict[str, str]:
    password = "NotebookPassword123#"
    response = await client.post("/auth/register", json={"email": email, "password": password})
    assert response.status_code == 201
    response = await client.post("/auth/jwt/login", data={"username": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.asyncio
async def test_worlds_are_isolated_by_owner(test_client):
    owner = await auth_headers(test_client, "owner@example.com")
    stranger = await auth_headers(test_client, "stranger@example.com")
    response = await test_client.post("/api/worlds", headers=owner, json={"name": "The Saltlands"})
    assert response.status_code == 201
    world_id = response.json()["id"]

    response = await test_client.get(f"/api/worlds/{world_id}/entries", headers=stranger)
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_links_survive_entry_renames(test_client):
    headers = await auth_headers(test_client, "writer@example.com")
    world = (await test_client.post("/api/worlds", headers=headers, json={"name": "The Saltlands"})).json()
    first = (await test_client.post(f"/api/worlds/{world['id']}/entries", headers=headers, json={"title": "Old Name", "plain_text": "A note."})).json()
    second = (await test_client.post(f"/api/worlds/{world['id']}/entries", headers=headers, json={"title": "Source", "plain_text": "Linked note."})).json()

    response = await test_client.post(f"/api/entries/{second['id']}/links", headers=headers, json={"target_entry_id": first["id"]})
    assert response.status_code == 201
    response = await test_client.patch(f"/api/entries/{first['id']}", headers=headers, json={"title": "New Name", "expected_revision": 1})
    assert response.status_code == 200

    response = await test_client.get(f"/api/entries/{first['id']}/backlinks", headers=headers)
    assert response.status_code == 200
    assert response.json()[0]["source_entry_id"] == second["id"]
