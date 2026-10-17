import json

import httpx
import pytest
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from sqlalchemy.ext.asyncio import async_sessionmaker

from app import generation, research
from app.config import settings
from app.generation import GroundedReport, validate_report
from app.routes import insights
from commands import worker
from tests.routes.test_insights import world_and_entries
from tests.routes.test_notebook import auth_headers


def report_payload(quote="Akbar governed through appointed provincial officials."):
    return {"claims": [{"heading": "Provincial administration", "text": "Akbar used provincial officials to govern.", "evidence": [{"source": 1, "quote": quote}]}], "uncertainty": "The surviving evidence is partial.", "writing_exercise": ""}


def test_invented_citations_are_rejected():
    report = GroundedReport.model_validate(report_payload())
    validate_report(report, ["Akbar governed through appointed provincial officials."])
    with pytest.raises(ValueError):
        validate_report(report, ["A completely unrelated source."])
    report.claims[0].evidence[0].source = 4
    with pytest.raises(ValueError):
        validate_report(report, ["Akbar governed through appointed provincial officials."])
    report.claims[0].evidence = []
    with pytest.raises(ValueError):
        validate_report(report, ["Akbar governed through appointed provincial officials."])


@pytest.mark.asyncio
async def test_topic_research_is_private_owned_and_validated(test_client):
    owner = await auth_headers(test_client, "topic@example.com")
    stranger = await auth_headers(test_client, "topic-other@example.com")
    world, entries = await world_and_entries(test_client, owner)
    base = f"/api/worlds/{world['id']}/research"
    payload = {"question": "Mughal Empire under Akbar", "mode": "deep"}
    assert (await test_client.post(base, headers=stranger, json=payload)).status_code == 404
    brief = (await test_client.post(base, headers=owner, json=payload)).json()
    assert brief["entry_id"] is None and brief["selected_passage"] == "" and brief["mode"] == "deep"
    assert brief["status"] == "draft"
    assert (await test_client.post(base, headers=owner, json={**payload, "selected_passage": "Private passage."})).status_code == 422
    assert (await test_client.post(base, headers=owner, json={**payload, "question": "   "})).status_code == 422
    assert (await test_client.post(base, headers=owner, json={**payload, "mode": "unbounded"})).status_code == 422
    path = f"/api/research/{brief['id']}/approve"
    assert (await test_client.post(path, headers=stranger, json={"question": payload["question"], "approved": True})).status_code == 404


@pytest.mark.asyncio
async def test_deep_research_sources_report_and_privacy(test_client, engine, monkeypatch):
    owner = await auth_headers(test_client, "deep@example.com")
    world, entries = await world_and_entries(test_client, owner)
    brief = (await test_client.post(f"/api/worlds/{world['id']}/research", headers=owner, json={"question": "Mughal Empire under Akbar", "mode": "deep", "entry_id": entries[0]["id"], "selected_passage": "Private passage."})).json()
    for name, value in {"TAVILY_API_KEY": "fake", "GENERATION_API_KEY": "fake", "GENERATION_API_BASE_URL": "https://generation.example/v1", "GENERATION_MODEL": "test-model", "WORKER_POLL_SECONDS": 0}.items():
        monkeypatch.setattr(settings, name, value)
    approved = await test_client.post(f"/api/research/{brief['id']}/approve", headers=owner, json={"question": brief["question"], "approved": True})
    assert approved.status_code == 202
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(worker, "async_session_maker", factory)
    outbound = []

    def handler(request):
        body = json.loads(request.content)
        outbound.append(body)
        if request.url.host == "api.tavily.com":
            return httpx.Response(200, json={"results": [{"url": "https://museum.example/akbar", "title": "Museum account", "content": "Akbar governed through appointed provincial officials.", "raw_content": "Akbar governed through appointed provincial officials. More source context."}]})
        name = body["response_format"]["json_schema"]["name"]
        result = {"queries": ["Akbar provincial government sources", "Mughal taxation scholarship", "Mughal primary accounts"]} if name == "ResearchPlan" else {"claims": [{"heading": "Administration", "text": "Akbar appointed provincial officials.", "evidence_ids": ["s1q1"]}], "uncertainty": "Limited source coverage.", "writing_exercise": ""}
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(result)}}]})

    original = httpx.AsyncClient
    monkeypatch.setattr(research.httpx, "AsyncClient", lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs))
    connection = settings.TEST_DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://", 1)
    async with AsyncPostgresSaver.from_conn_string(connection) as saver:
        await saver.setup()
        await worker.execute_job(await worker.claim_job(), saver)
    saved = (await test_client.get(f"/api/worlds/{world['id']}/research", headers=owner)).json()[0]
    assert saved["status"] == "completed"
    assert len(saved["search_queries"]) == 4 and len(saved["sources"]) == 1  # deduplicated
    assert saved["report"]["claims"][0]["evidence"][0]["source"] == 1
    assert "Private passage" not in json.dumps(outbound) and "Lighthouse" not in json.dumps(outbound)
    assert len([body for body in outbound if "query" in body]) == 4
    exported = (await test_client.get(f"/api/worlds/{world['id']}/export", headers=owner)).json()
    assert exported["research_briefs"][0]["report"] == saved["report"]


@pytest.mark.asyncio
async def test_notebook_answer_is_scoped_and_cited(test_client, monkeypatch):
    owner = await auth_headers(test_client, "answer@example.com")
    stranger = await auth_headers(test_client, "answer-other@example.com")
    world, entries = await world_and_entries(test_client, owner)
    seen = []

    async def fake_synthesis(question, sources):
        seen.extend(sources)
        return GroundedReport.model_validate(report_payload(sources[0]["text"][:20]))

    monkeypatch.setattr(insights, "synthesize", fake_synthesis)
    path = f"/api/worlds/{world['id']}/answer"
    assert (await test_client.post(path, headers=stranger, json={"question": "lighthouse"})).status_code == 404
    result = (await test_client.post(path, headers=owner, json={"question": "lighthouse"})).json()
    assert result["report"]["claims"] and len(seen) == 2
    seen.clear()
    empty = (await test_client.post(path, headers=owner, json={"question": "unicorn"})).json()
    assert empty["report"] is None and seen == []


@pytest.mark.asyncio
async def test_generation_rejects_truncation_without_leaking_secrets(monkeypatch):
    monkeypatch.setattr(settings, "GENERATION_API_KEY", "private-secret")
    monkeypatch.setattr(settings, "GENERATION_MODEL", "test")
    monkeypatch.setattr(settings, "GENERATION_API_BASE_URL", "https://generation.example/v1")
    original = httpx.AsyncClient
    monkeypatch.setattr(generation.httpx, "AsyncClient", lambda **kwargs: original(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"choices": [{"finish_reason": "length", "message": {"content": "{}"}}]})), **kwargs))
    with pytest.raises(ValueError, match="complete supported answer"):
        await generation.generate(GroundedReport, "Research", {})


def test_concept_evidence_accepts_500_words_without_character_limit():
    quote = " ".join(["longword"] * 500)
    assert worker.concept_evidence_start("Prefix " + quote, quote) == 7
    with pytest.raises(worker.InvalidWorkflow, match="500-word limit"):
        worker.concept_evidence_start(quote + " extra", quote + " extra")


@pytest.mark.parametrize("quote", ["", "   ", "Invented passage"])
def test_concept_evidence_still_requires_exact_nonempty_source(quote):
    with pytest.raises(worker.InvalidWorkflow, match="does not match"):
        worker.concept_evidence_start("Actual source passage", quote)


def test_invalid_concepts_are_discarded_without_blocking_source_embedding():
    text = "The dragon arrived at dawn."
    extracted = generation.Concepts.model_validate({"concepts": [
        {"term": "Dragon", "quote": "dragon arrived"},
        {"term": "Invented", "quote": "The wizard flew away."},
        {"term": "Empty", "quote": ""},
    ]})
    result = worker.verified_concepts(text, extracted)
    assert result["rejected_concepts"] == 2
    assert len(result["concepts"]) == 1
    concept = result["concepts"][0]
    assert text[concept["start"]:concept["end"]] == concept["evidence"]
    assert worker.verified_concepts(text, generation.Concepts(concepts=extracted.concepts[1:])) == {"concepts": [], "rejected_concepts": 2}
