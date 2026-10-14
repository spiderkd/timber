from datetime import datetime, timedelta, timezone
import json
from uuid import UUID

import httpx
import pytest
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.config import settings
from app.models import EmbeddingChunk, WorkflowRun
from app.routes import insights
from app import research
from commands import worker
from tests.routes.test_notebook import auth_headers


async def world_and_entries(client, headers):
    world = (await client.post("/api/worlds", headers=headers, json={"name": "Evidence"})).json()
    entries = []
    for title, text in [("Lighthouse", "The lighthouse watches the winter fog. Private passage."), ("Winter", "Winter fog conceals the lighthouse from sailors.")]:
        entries.append((await client.post(f"/api/worlds/{world['id']}/entries", headers=headers, json={"title": title, "plain_text": text})).json())
    return world, entries


@pytest.mark.asyncio
async def test_explore_mirror_and_exact_citations(test_client):
    owner = await auth_headers(test_client, "insights@example.com")
    stranger = await auth_headers(test_client, "insights-stranger@example.com")
    world, entries = await world_and_entries(test_client, owner)
    base = f"/api/worlds/{world['id']}"
    assert (await test_client.get(f"{base}/retrieve?q=fog", headers=stranger)).status_code == 404
    search = (await test_client.get(f"{base}/retrieve?q=lighthouse", headers=owner)).json()
    assert len(search["passages"]) == 2
    for citation in search["passages"]:
        entry = next(entry for entry in entries if entry["id"] == citation["entry_id"])
        assert citation["passage"] == entry["plain_text"][citation["start"]:citation["end"]]
        assert citation["revision_number"] == entry["revision_number"]
    assert (await test_client.get(f"{base}/retrieve?q=unicorn", headers=owner)).json()["passages"] == []
    relationship = await test_client.post(f"{base}/relationships", headers=owner, json={"source_entry_id": entries[0]["id"], "target_entry_id": entries[1]["id"], "relationship_type": "parent of"})
    assert relationship.status_code == 201
    assert (await test_client.post(f"{base}/events", headers=owner, json={"title": "First winter", "fictional_date": "Year 4", "sort_order": 4})).status_code == 201
    graph = (await test_client.get(f"{base}/explore", headers=owner)).json()
    assert graph["relationships"][0]["relationship_type"] == "parent of"
    assert graph["events"][0]["fictional_date"] == "Year 4"
    mirror = (await test_client.get(f"{base}/mirror", headers=owner)).json()
    assert any(theme["term"] == "lighthouse" for theme in mirror["themes"])
    assert "character" in mirror["neglected_types"]
    assert "score" not in mirror
    exported = (await test_client.get(f"{base}/export", headers=owner)).json()
    assert len(exported["relationships"]) == 1
    assert len(exported["events"]) == 1


class FakeEmbeddings:
    name, model, dimensions = "test", "offline-model", 3

    def __init__(self):
        self.calls = 0

    async def embed(self, texts, *, query=False):
        self.calls += 1
        if self.calls == 1:
            raise httpx.ConnectError("Injected transient failure")
        return [[1.0, 0.0, 0.0] for _ in texts]


@pytest.mark.asyncio
async def test_durable_analysis_retries_deduplicates_and_invalidates(test_client, engine, monkeypatch):
    owner = await auth_headers(test_client, "worker@example.com")
    world, entries = await world_and_entries(test_client, owner)
    provider = FakeEmbeddings()
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(worker, "async_session_maker", factory)
    monkeypatch.setattr(worker, "get_embedding_provider", lambda: provider)
    monkeypatch.setattr(insights, "get_embedding_provider", lambda: provider)
    monkeypatch.setattr(settings, "WORKER_POLL_SECONDS", 0)
    path = f"/api/entries/{entries[0]['id']}/analyze"
    first = (await test_client.post(path, headers=owner)).json()
    duplicate = (await test_client.post(path, headers=owner)).json()
    assert first["id"] == duplicate["id"]
    connection = settings.TEST_DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://", 1)
    async with AsyncPostgresSaver.from_conn_string(connection) as saver:
        await saver.setup()
        run = await worker.claim_job()
        await worker.execute_job(run, saver)
        async with factory() as db:
            failed = await db.get(WorkflowRun, UUID(first["id"]))
            assert failed.status == "queued"
            assert failed.attempts == 1
            failed.updated_at = datetime.now(timezone.utc) - timedelta(seconds=1)
            await db.commit()
        run = await worker.claim_job()
        await worker.execute_job(run, saver)
        async with factory() as db:
            complete = await db.get(WorkflowRun, UUID(first["id"]))
            assert complete.status == "completed"
            assert complete.attempts == 2
            assert complete.result_data["chunks"] == 1
        second = (await test_client.post(f"/api/entries/{entries[1]['id']}/analyze", headers=owner)).json()
        await worker.execute_job(await worker.claim_job(), saver)
        assert (await test_client.get(f"/api/worlds/{world['id']}/workflows", headers=owner)).status_code == 200
        suggestions = (await test_client.get(f"/api/entries/{entries[1]['id']}/suggestions", headers=owner)).json()
        assert len(suggestions) == 1
        assert suggestions[0]["status"] == "suggested"
        assert second["id"] != first["id"]
    updated = await test_client.patch(f"/api/entries/{entries[0]['id']}", headers=owner, json={"plain_text": "Changed source", "expected_revision": 1})
    assert updated.status_code == 200
    assert (await test_client.get(f"/api/entries/{entries[1]['id']}/suggestions", headers=owner)).json() == []
    assert (await test_client.post(f"/api/suggestions/{suggestions[0]['id']}/accept", headers=owner)).status_code == 409
    async with factory() as db:
        chunks = (await db.execute(select(EmbeddingChunk).where(EmbeddingChunk.entry_id == UUID(entries[0]["id"])))).scalars().all()
        assert all(chunk.is_stale for chunk in chunks)
    await test_client.patch(f"/api/entries/{entries[0]['id']}", headers=owner, json={"is_archived": True, "expected_revision": 2})
    async with factory() as db:
        assert (await db.execute(select(EmbeddingChunk).where(EmbeddingChunk.entry_id == UUID(entries[0]["id"])))).scalars().all() == []


@pytest.mark.asyncio
async def test_research_requires_approval_and_sends_only_question(test_client, engine, monkeypatch):
    owner = await auth_headers(test_client, "research@example.com")
    stranger = await auth_headers(test_client, "research-stranger@example.com")
    world, entries = await world_and_entries(test_client, owner)
    request = {"entry_id": entries[0]["id"], "selected_passage": "Private passage.", "question": "How does fog form?"}
    brief = (await test_client.post(f"/api/worlds/{world['id']}/research", headers=owner, json=request)).json()
    assert brief["status"] == "draft"
    path = f"/api/research/{brief['id']}/approve"
    assert (await test_client.post(path, headers=owner, json={"question": request["question"], "approved": False})).status_code == 422
    assert (await test_client.post(path, headers=stranger, json={"question": request["question"], "approved": True})).status_code == 404
    monkeypatch.setattr(settings, "TAVILY_API_KEY", "fake-test-key")
    monkeypatch.setattr(settings, "WORKER_POLL_SECONDS", 0)
    response = await test_client.post(path, headers=owner, json={"question": "Why does fog form near water?", "approved": True})
    assert response.status_code == 202
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(worker, "async_session_maker", factory)
    outbound = []
    def handler(request):
        outbound.append(json.loads(request.content))
        return httpx.Response(200, json={"results": [{"url": "https://example.com/fog", "title": "Fog", "content": "Fog consists of suspended water droplets.", "raw_content": "Public source text."}]})
    original = httpx.AsyncClient
    monkeypatch.setattr(research.httpx, "AsyncClient", lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs))
    connection = settings.TEST_DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://", 1)
    async with AsyncPostgresSaver.from_conn_string(connection) as saver:
        await saver.setup()
        run = await worker.claim_job()
        await worker.execute_job(run, saver)
    assert outbound[0]["query"] == "Why does fog form near water?"
    assert "Private passage" not in json.dumps(outbound)
    assert "Lighthouse" not in json.dumps(outbound)
    saved = (await test_client.get(f"/api/worlds/{world['id']}/research", headers=owner)).json()[0]
    assert saved["status"] == "completed"
    assert saved["sources"][0]["retrieved_at"]
    assert saved["sources"][0]["fetched_text"] == "Public source text."
    assert saved["fictional_applications"] and saved["uncertainty"]
