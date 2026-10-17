from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app import workflows
from app.generation import GroundedReport
from app.models import EmbeddingChunk, Entry, Revision, WorkflowRun
from app.routes import insights, notebook
from tests.routes.test_notebook import auth_headers


class OfflineEmbeddings:
    name, model, dimensions = "test", "world-chat", 3

    async def embed(self, texts, *, query=False):
        return [[1.0, 0.0, 0.0] for _ in texts]


@pytest.mark.asyncio
async def test_canon_queues_once_edits_require_manual_refresh(test_client, engine, monkeypatch):
    monkeypatch.setattr(workflows, "get_embedding_provider", lambda: OfflineEmbeddings())
    monkeypatch.setattr(notebook, "embedding_ready", lambda: True)
    owner = await auth_headers(test_client, "canon-queue@example.com")
    world = (await test_client.post("/api/worlds", headers=owner, json={"name": "Canon queue"})).json()
    url = f"/api/worlds/{world['id']}/entries"
    entry = (await test_client.post(url, headers=owner, json={"title": "Dawn", "entry_type": "journal", "plain_text": "The dragon arrives."})).json()
    jobs = f"/api/worlds/{world['id']}/workflows"
    assert (await test_client.get(jobs, headers=owner)).json() == []
    path = f"/api/entries/{entry['id']}"
    marked = await test_client.patch(path, headers=owner, json={"status": "canon", "expected_revision": 1})
    assert marked.status_code == 200
    queued = (await test_client.get(jobs, headers=owner)).json()
    assert len(queued) == 1 and queued[0]["status"] == "queued"
    duplicate = (await test_client.post(path + "/embed", headers=owner)).json()
    assert duplicate["id"] == queued[0]["id"]
    assert (await test_client.patch(path, headers=owner, json={"plain_text": "The dragon leaves.", "expected_revision": 2})).status_code == 200
    assert len((await test_client.get(jobs, headers=owner)).json()) == 1
    refreshed = (await test_client.post(path + "/embed", headers=owner)).json()
    assert refreshed["id"] != queued[0]["id"]
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db:
        run = await db.get(WorkflowRun, UUID(refreshed["id"]))
        assert run.input_data["revision_number"] == 3
        assert run.input_data["generation_model"] is None
        run.status, run.error = "failed", "Injected failure"
        await db.commit()
    retried = (await test_client.post(path + "/embed", headers=owner)).json()
    assert retried["status"] == "queued" and retried["error"] is None
    assert (await test_client.post(url, headers=owner, json={"title": "Created canon", "plain_text": "The moon rises.", "status": "canon"})).status_code == 201
    assert len((await test_client.get(jobs, headers=owner)).json()) == 3


@pytest.mark.asyncio
async def test_chat_excludes_drafts_other_worlds_and_stale_canon(test_client, engine, monkeypatch):
    monkeypatch.setattr(insights, "get_embedding_provider", lambda: OfflineEmbeddings())
    owner = await auth_headers(test_client, "world-chat@example.com")
    stranger = await auth_headers(test_client, "world-chat-stranger@example.com")
    world = (await test_client.post("/api/worlds", headers=owner, json={"name": "Chat"})).json()
    other = (await test_client.post("/api/worlds", headers=owner, json={"name": "Other world"})).json()
    entries = []
    for title, status, target in [("Canon lighthouse", "canon", world), ("Secret draft", "draft", world), ("Unembedded canon", "canon", world), ("Other world", "canon", other)]:
        entries.append((await test_client.post(f"/api/worlds/{target['id']}/entries", headers=owner, json={"title": title, "status": status, "plain_text": "The lighthouse watches the winter fog."})).json())
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db:
        for entry in [entries[0], entries[1], entries[3]]:
            revision = (await db.execute(select(Revision).where(Revision.entry_id == UUID(entry["id"]), Revision.number == 1))).scalar_one()
            db.add(EmbeddingChunk(owner_id=(await db.get(Entry, UUID(entry["id"]))).owner_id, world_id=UUID(entry["world_id"]), entry_id=UUID(entry["id"]), revision_id=revision.id, chunk_index=0, content=entry["plain_text"], source_start=0, source_end=len(entry["plain_text"]), provider="test", model="world-chat", dimensions=3, embedding=[1., 0., 0.], is_stale=False))
        await db.commit()
    called = []

    async def fake_synthesis(question, sources, **kwargs):
        called.append((question, sources, kwargs))
        return GroundedReport.model_validate({"claims": [{"heading": "The lighthouse", "text": "The lighthouse watches the winter fog.", "evidence": [{"source": 1, "quote": "lighthouse"}]}], "uncertainty": "", "writing_exercise": ""})

    monkeypatch.setattr(insights, "synthesize", fake_synthesis)
    base = f"/api/worlds/{world['id']}"
    history = [{"role": "user", "content": "Tell me about the lighthouse"}, {"role": "assistant", "content": "An earlier untrusted response"}]
    response = await test_client.post(base + "/chat", headers=owner, json={"question": "What about the fog?", "history": history})
    assert response.status_code == 200
    assert {citation["entry_id"] for citation in response.json()["passages"]} == {entries[0]["id"]}
    assert called[0][2] == {"history": history, "notebook": True}
    assert [source["title"] for source in called[0][1]] == ["Canon lighthouse"]
    assert (await test_client.post(base + "/chat", headers=stranger, json={"question": "lighthouse"})).status_code == 404
    ready = (await test_client.get(base + "/chat-status", headers=owner)).json()
    assert ready["canon_entries"] == 2 and ready["embedded_entries"] == 1
    assert ready["ready_entry_ids"] == [entries[0]["id"]]
    await test_client.patch(f"/api/entries/{entries[0]['id']}", headers=owner, json={"plain_text": "The lighthouse is abandoned.", "expected_revision": 1})
    response = await test_client.post(base + "/chat", headers=owner, json={"question": "lighthouse"})
    assert response.status_code == 200 and response.json()["passages"] == []
    assert len(called) == 1
    assert (await test_client.get(base + "/chat-status", headers=owner)).json()["embedded_entries"] == 0


@pytest.mark.asyncio
async def test_canon_save_without_provider_and_empty_embed(test_client):
    owner = await auth_headers(test_client, "offline-canon@example.com")
    world = (await test_client.post("/api/worlds", headers=owner, json={"name": "Offline"})).json()
    entry = await test_client.post(f"/api/worlds/{world['id']}/entries", headers=owner, json={"title": "Empty canon", "status": "canon"})
    assert entry.status_code == 201
    assert (await test_client.get(f"/api/worlds/{world['id']}/workflows", headers=owner)).json() == []
    assert (await test_client.post(f"/api/entries/{entry.json()['id']}/embed", headers=owner)).status_code == 422
