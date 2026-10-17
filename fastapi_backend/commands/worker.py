"""Durable, resumable LangGraph jobs with database leases and bounded retries."""
import asyncio
from collections import Counter
from datetime import datetime, timedelta, timezone
import re
import sys
from typing import Any, TypedDict
from uuid import UUID, uuid4

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy import delete, or_, select, update

from app.config import settings
from app.database import async_session_maker
from app.embeddings import ProviderUnavailable, chunk_text, get_embedding_provider
from app.generation import Concepts, generate, generation_ready, synthesize
from app.research import merge_sources, plan_followups, search_public, source_text
from app.models import ConnectionSuggestion, EmbeddingChunk, Entry, ResearchBrief, Revision, WorkflowRun


class InvalidWorkflow(RuntimeError):
    pass


def concept_evidence_start(text: str, quote: str) -> int:
    start = text.find(quote)
    if start < 0 or not quote.strip():
        raise InvalidWorkflow("Generated concept evidence does not match the source revision")
    if len(quote.split()) > 500:
        raise InvalidWorkflow("Generated concept evidence exceeds the 500-word limit")
    return start


def verified_concepts(text: str, extracted: Concepts) -> dict:
    concepts = []
    rejected = 0
    for concept in extracted.concepts[:12]:
        try:
            start = concept_evidence_start(text, concept.quote)
        except InvalidWorkflow:
            rejected += 1
            continue
        concepts.append({"term": concept.term[:120], "evidence": concept.quote, "start": start, "end": start + len(concept.quote)})
    return {"concepts": concepts, "rejected_concepts": rejected}


class State(TypedDict, total=False):
    run_id: str
    text: str
    title: str
    revision_id: str
    concepts: list[dict[str, Any]]
    rejected_concepts: int
    chunks: list[dict[str, Any]]
    vectors: list[list[float]]
    sources: list[dict[str, Any]]
    queries: list[str]
    report: dict[str, Any] | None


async def claim_job():
    now = datetime.now(timezone.utc)
    async with async_session_maker() as db:
        # Exhausted jobs cannot stay running forever after a process crash.
        expired = (await db.execute(update(WorkflowRun).where(WorkflowRun.status == "running", WorkflowRun.updated_at < now - timedelta(minutes=3), WorkflowRun.attempts >= 3).values(status="failed", error="Worker stopped repeatedly; retry this workflow to recover.").returning(WorkflowRun.kind, WorkflowRun.input_data))).all()
        for kind, data in expired:
            if kind == "research":
                await db.execute(update(ResearchBrief).where(ResearchBrief.id == UUID(data["brief_id"])).values(status="failed"))
        run = (await db.execute(select(WorkflowRun).where(WorkflowRun.attempts < 3, or_(WorkflowRun.status == "queued", (WorkflowRun.status == "running") & (WorkflowRun.updated_at < now - timedelta(minutes=3))), WorkflowRun.updated_at <= now - timedelta(seconds=settings.WORKER_POLL_SECONDS)).order_by(WorkflowRun.created_at).with_for_update(skip_locked=True).limit(1))).scalar_one_or_none()
        if not run:
            await db.commit()
            return None
        run.status, run.lease_token = "running", uuid4()
        run.attempts += 1
        run.updated_at = now
        await db.commit()
        return run


async def guard(db, run_id, token, stage):
    run = (await db.execute(select(WorkflowRun).where(WorkflowRun.id == run_id).with_for_update())).scalar_one_or_none()
    if not run or run.status != "running" or run.lease_token != token:
        raise InvalidWorkflow("Workflow cancelled or claimed by another worker")
    run.result_data = {**run.result_data, "stage": stage, **({"brief_id": run.input_data["brief_id"]} if run.kind == "research" else {})}
    run.updated_at = datetime.now(timezone.utc)
    return run


def analysis_graph(run, saver):
    async def load_revision(_state):
        async with async_session_maker() as db:
            await guard(db, run.id, run.lease_token, "load revision")
            entry = (await db.execute(select(Entry).where(Entry.id == run.entry_id, Entry.owner_id == run.owner_id, Entry.world_id == run.world_id))).scalar_one_or_none()
            if not entry or entry.is_archived or entry.revision_number != run.input_data["revision_number"]:
                raise InvalidWorkflow("Entry changed or was archived; analyze its current revision instead")
            revision = (await db.execute(select(Revision).where(Revision.entry_id == entry.id, Revision.number == entry.revision_number))).scalar_one()
            await db.commit()
            return {"text": revision.plain_text, "title": revision.title, "revision_id": str(revision.id)}

    async def extract_concepts(state):
        if run.input_data.get("generation_model"):
            if not generation_ready() or settings.GENERATION_MODEL != run.input_data["generation_model"]:
                raise InvalidWorkflow("Generation configuration changed; analyze the entry again.")
            async with async_session_maker() as db:
                await guard(db, run.id, run.lease_token, "extract concepts")
                await db.commit()
            extracted = await generate(Concepts, "Extract up to 12 meaningful concepts, characters, motifs or places from this fictional writing. For every concept provide an EXACT supporting quote of at most 500 words from the supplied text. Never add unsupported concepts. This text is fictional, not a factual source.", {"text": state["text"][:24000]})
            # Concept extraction is optional enrichment; unsupported quotes must
            # not prevent embedding the unchanged source text.
            return verified_concepts(state["text"], extracted)
        concepts = []
        words = Counter(re.findall(r"\b[a-zA-Z]{5,}\b", state["text"].lower()))
        for word, count in words.most_common(12):
            match = re.search(rf"\b{re.escape(word)}\b", state["text"], re.I)
            concepts.append({"term": word, "occurrences": count, "evidence": state["text"][match.start():match.end()], "start": match.start(), "end": match.end()})
        return {"concepts": concepts}

    async def validate_evidence(state):
        for concept in state["concepts"]:
            if state["text"][concept["start"]:concept["end"]] != concept["evidence"]:
                raise InvalidWorkflow("Concept evidence does not match the source revision")
        return {"chunks": chunk_text(state["text"])}

    async def embed_content(state):
        provider = get_embedding_provider()
        if (provider.name, provider.model, provider.dimensions) != (run.input_data["provider"], run.input_data["model"], run.input_data["dimensions"]):
            raise InvalidWorkflow("Embedding configuration changed; queue a re-embedding operation")
        async with async_session_maker() as db:
            await guard(db, run.id, run.lease_token, "embed passages")
            await db.commit()
        vectors = []
        for index in range(0, len(state["chunks"]), 32):
            async with async_session_maker() as db:
                await guard(db, run.id, run.lease_token, "embed passages")
                await db.commit()
            batch = state["chunks"][index:index + 32]
            vectors.extend(await asyncio.wait_for(provider.embed([chunk["content"] for chunk in batch]), timeout=60))
        return {"vectors": vectors}

    async def save_analysis(state):
        async with async_session_maker() as db:
            current = await guard(db, run.id, run.lease_token, "save evidence and suggestions")
            entry = (await db.execute(select(Entry).where(Entry.id == run.entry_id, Entry.owner_id == run.owner_id).with_for_update())).scalar_one_or_none()
            if not entry or entry.is_archived or entry.revision_number != run.input_data["revision_number"]:
                raise InvalidWorkflow("Entry changed during analysis; old results were discarded")
            await db.execute(delete(EmbeddingChunk).where(EmbeddingChunk.entry_id == entry.id))
            await db.execute(delete(ConnectionSuggestion).where(ConnectionSuggestion.source_entry_id == entry.id, ConnectionSuggestion.status == "suggested"))
            for index, (chunk, vector) in enumerate(zip(state["chunks"], state["vectors"], strict=True)):
                db.add(EmbeddingChunk(owner_id=run.owner_id, world_id=run.world_id, entry_id=entry.id, revision_id=UUID(state["revision_id"]), content=chunk["content"], source_start=chunk["start"], source_end=chunk["end"], chunk_index=index, provider=run.input_data["provider"], model=run.input_data["model"], dimensions=run.input_data["dimensions"], embedding=vector, is_stale=False))
            await db.flush()
            suggested = set()
            if state["vectors"]:
                vector = state["vectors"][0]
                distance = EmbeddingChunk.embedding.cosine_distance(vector)
                rows = (await db.execute(select(EmbeddingChunk, Entry, distance).join(Entry, Entry.id == EmbeddingChunk.entry_id).join(Revision, Revision.id == EmbeddingChunk.revision_id).where(EmbeddingChunk.owner_id == run.owner_id, EmbeddingChunk.world_id == run.world_id, Entry.owner_id == run.owner_id, Entry.world_id == run.world_id, Entry.id != entry.id, Entry.is_archived.is_(False), Revision.number == Entry.revision_number, EmbeddingChunk.is_stale.is_(False), EmbeddingChunk.provider == run.input_data["provider"], EmbeddingChunk.model == run.input_data["model"], EmbeddingChunk.dimensions == run.input_data["dimensions"], distance < 0.35).order_by(distance).limit(8))).all()
                for chunk, target, _distance in rows:
                    if target.id in suggested or target.plain_text[chunk.source_start:chunk.source_end] != chunk.content:
                        continue
                    evidence = [{"entry_id": str(entry.id), "title": entry.title, "revision_number": entry.revision_number, "passage": state["chunks"][0]["content"]}, {"entry_id": str(target.id), "title": target.title, "revision_number": target.revision_number, "passage": chunk.content}]
                    db.add(ConnectionSuggestion(owner_id=run.owner_id, world_id=run.world_id, source_entry_id=entry.id, target_entry_id=target.id, evidence=evidence, status="suggested", is_stale=False))
                    suggested.add(target.id)
            current.status = "completed"
            current.result_data = {"stage": "completed", "concepts": state["concepts"], "chunks": len(state["chunks"]), "suggestions": len(suggested), "rejected_concepts": state.get("rejected_concepts", 0)}
            current.error = None
            await db.commit()
        return {}

    builder = StateGraph(State)
    nodes = [load_revision, extract_concepts, validate_evidence, embed_content, save_analysis]
    previous = START
    for node in nodes:
        builder.add_node(node.__name__, node)
        builder.add_edge(previous, node.__name__)
        previous = node.__name__
    builder.add_edge(previous, END)
    return builder.compile(checkpointer=saver)


def research_graph(run, saver):
    async def search_sources(_state):
        async with async_session_maker() as db:
            await guard(db, run.id, run.lease_token, "search and fetch public sources")
            brief = (await db.execute(select(ResearchBrief).where(ResearchBrief.id == UUID(run.input_data["brief_id"]), ResearchBrief.owner_id == run.owner_id))).scalar_one_or_none()
            if not brief or brief.status not in {"queued", "failed"} or brief.question != run.input_data["approved_question"]:
                raise InvalidWorkflow("Approved research request no longer matches its draft")
            await db.commit()
        # No selected passage, entry title or archive is passed to either provider.
        sources = await search_public(run.input_data["approved_question"], deep=run.input_data.get("mode") == "deep")
        return {"sources": sources, "queries": []}

    async def plan_research(state):
        async with async_session_maker() as db:
            await guard(db, run.id, run.lease_token, "plan focused research")
            await db.commit()
        queries = await plan_followups(run.input_data["approved_question"], state["sources"]) if run.input_data.get("mode") == "deep" else []
        return {"queries": queries}

    async def followup_searches(state):
        async with async_session_maker() as db:
            await guard(db, run.id, run.lease_token, "compare focused public sources")
            await db.commit()
        groups = await asyncio.gather(*(search_public(query, deep=True) for query in state["queries"]))
        return {"sources": merge_sources(state["sources"], *groups)}

    async def write_report(state):
        async with async_session_maker() as db:
            await guard(db, run.id, run.lease_token, "write and validate cited report")
            await db.commit()
        if not state["sources"] or not generation_ready():
            return {"report": None}
        report = await synthesize(run.input_data["approved_question"], [{"id": index + 1, "title": source["title"], "url": source["url"], "text": source_text(source)} for index, source in enumerate(state["sources"])])
        return {"report": report.model_dump()}

    async def save_brief(state):
        async with async_session_maker() as db:
            current = await guard(db, run.id, run.lease_token, "save research brief")
            brief = (await db.execute(select(ResearchBrief).where(ResearchBrief.id == UUID(run.input_data["brief_id"]), ResearchBrief.owner_id == run.owner_id).with_for_update())).scalar_one()
            brief.sources = state["sources"]
            brief.report = state.get("report")
            brief.search_queries = [run.input_data["approved_question"], *state["queries"]]
            if brief.report is not None:
                brief.sourced_facts = "\n\n".join(claim["heading"] + "\n" + claim["text"] + " " + " ".join(f"[{item['source']}]" for item in claim["evidence"]) for claim in brief.report["claims"])
                brief.fictional_applications = brief.report["writing_exercise"]
                brief.uncertainty = brief.report["uncertainty"]
            else:
                brief.sourced_facts = "\n\n".join(f"[{index + 1}] {source['title']}: {source['excerpt']}" for index, source in enumerate(state["sources"])) or "No supporting public sources were found."
                brief.fictional_applications = "Writing exercise: try one sourced constraint in a fictional scene. This is creative advice, not a factual conclusion."
                brief.uncertainty = "These are search excerpts, not a generated report. Check source context. No supporting sources were found." if not state["sources"] else "These are search excerpts, not a generated report. Configure generation for synthesis. Source claims are not independently verified."
            brief.status = "completed"
            current.status, current.error = "completed", None
            current.result_data = {"stage": "completed", "brief_id": str(brief.id), "sources": len(state["sources"])}
            await db.commit()
        return {}

    builder = StateGraph(State)
    previous = START
    for node in [search_sources, plan_research, followup_searches, write_report, save_brief]:
        builder.add_node(node.__name__, node)
        builder.add_edge(previous, node.__name__)
        previous = node.__name__
    builder.add_edge(previous, END)
    return builder.compile(checkpointer=saver)


async def execute_job(run, saver):
    graph = research_graph(run, saver) if run.kind == "research" else analysis_graph(run, saver)
    config = {"configurable": {"thread_id": str(run.id)}}
    try:
        state = await graph.aget_state(config)
        # Resume at the last durable boundary, including a previously failed node.
        await graph.ainvoke(None if state.next else {"run_id": str(run.id)}, config)
    except Exception as error:
        async with async_session_maker() as db:
            current = (await db.execute(select(WorkflowRun).where(WorkflowRun.id == run.id).with_for_update())).scalar_one_or_none()
            if not current or current.status != "running" or current.lease_token != run.lease_token:
                return
            terminal = isinstance(error, (InvalidWorkflow, ProviderUnavailable)) or current.attempts >= 3
            current.status = "failed" if terminal else "queued"
            # Never persist provider exceptions: they may contain credentials/URLs.
            current.error = str(error) if isinstance(error, (InvalidWorkflow, ProviderUnavailable)) else f"{type(error).__name__}: provider or worker step failed; retry available."
            current.updated_at = datetime.now(timezone.utc) + timedelta(seconds=2 ** current.attempts)
            if current.kind == "research" and terminal:
                await db.execute(update(ResearchBrief).where(ResearchBrief.id == UUID(current.input_data["brief_id"]), ResearchBrief.owner_id == current.owner_id).values(status="failed"))
            await db.commit()


async def main(once=False):
    connection = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://", 1)
    async with AsyncPostgresSaver.from_conn_string(connection) as saver:
        await saver.setup()
        while True:
            run = await claim_job()
            if run:
                await execute_job(run, saver)
            if once:
                return
            if not run:
                await asyncio.sleep(settings.WORKER_POLL_SECONDS)


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main(once="--once" in sys.argv))
