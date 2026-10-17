from collections import Counter
from datetime import datetime, timedelta, timezone
import re
from uuid import UUID

import asyncio
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.workflows import enqueue, queue_embedding
from app.config import settings
from app.generation import generation_ready, synthesize
from app.database import get_async_session
from app.embeddings import ProviderUnavailable, chunk_text, get_embedding_provider, embedding_ready
from app.insights_schemas import ChatCreate, ChatStatus, AnswerCreate, AnswerRead, Citation, EventCreate, EventRead, ExploreRead, MirrorRead, RelationshipCreate, RelationshipRead, ResearchApproval, ResearchCreate, ResearchRead, SearchRead, SuggestionRead, WorkflowRead
from app.models import CanonStatus, Activity, ConnectionSuggestion, EmbeddingChunk, Entry, EntryLink, EntryType, Relationship, ResearchBrief, Revision, User, WorkflowRun, WorldEvent
from app.routes.notebook import owned_entry, owned_world
from app.schemas import LinkRead
from app.users import current_active_user

router = APIRouter(tags=["insights"])


@router.get("/worlds/{world_id}/explore", response_model=ExploreRead)
async def explore_world(world_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    entries = (await db.execute(select(Entry).where(Entry.world_id == world_id, Entry.owner_id == user.id, Entry.is_archived.is_(False)))).scalars().all()
    ids = [entry.id for entry in entries]
    rows = (await db.execute(select(EntryLink, Entry.title).join(Entry, Entry.id == EntryLink.target_entry_id).where(EntryLink.source_entry_id.in_(ids), EntryLink.target_entry_id.in_(ids)))).all()
    links = [LinkRead(id=link.id, source_entry_id=link.source_entry_id, target_entry_id=link.target_entry_id, label=link.label, title=title) for link, title in rows]
    relationships = (await db.execute(select(Relationship).where(Relationship.world_id == world_id, Relationship.source_entry_id.in_(ids), Relationship.target_entry_id.in_(ids)))).scalars().all()
    events = (await db.execute(select(WorldEvent).where(WorldEvent.world_id == world_id).order_by(WorldEvent.sort_order, WorldEvent.id))).scalars().all()
    return ExploreRead(entries=entries, links=links, relationships=relationships, events=events)


@router.post("/worlds/{world_id}/relationships", response_model=RelationshipRead, status_code=201)
async def add_relationship(world_id: UUID, payload: RelationshipCreate, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    source = await owned_entry(payload.source_entry_id, user, db)
    target = await owned_entry(payload.target_entry_id, user, db)
    if source.world_id != world_id or target.world_id != world_id or source.is_archived or target.is_archived or source.id == target.id:
        raise HTTPException(422, "Choose two different active pages in this world")
    relationship = Relationship(world_id=world_id, **payload.model_dump())
    db.add(relationship)
    await db.commit()
    await db.refresh(relationship)
    return relationship


@router.delete("/worlds/{world_id}/relationships/{relationship_id}", status_code=204)
async def delete_relationship(world_id: UUID, relationship_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    row = (await db.execute(select(Relationship).where(Relationship.id == relationship_id, Relationship.world_id == world_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(404, "Relationship not found")
    await db.delete(row)
    await db.commit()


@router.post("/worlds/{world_id}/events", response_model=EventRead, status_code=201)
async def add_event(world_id: UUID, payload: EventCreate, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    if payload.entry_id:
        entry = await owned_entry(payload.entry_id, user, db)
        if entry.world_id != world_id:
            raise HTTPException(422, "Event page belongs to another world")
    event = WorldEvent(world_id=world_id, **payload.model_dump())
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return event


@router.put("/worlds/{world_id}/events/{event_id}", response_model=EventRead)
async def update_event(world_id: UUID, event_id: UUID, payload: EventCreate, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    event = (await db.execute(select(WorldEvent).where(WorldEvent.id == event_id, WorldEvent.world_id == world_id))).scalar_one_or_none()
    if not event:
        raise HTTPException(404, "Event not found")
    if payload.entry_id:
        entry = await owned_entry(payload.entry_id, user, db)
        if entry.world_id != world_id:
            raise HTTPException(422, "Event page belongs to another world")
    for key, value in payload.model_dump().items():
        setattr(event, key, value)
    await db.commit()
    await db.refresh(event)
    return event


@router.delete("/worlds/{world_id}/events/{event_id}", status_code=204)
async def delete_event(world_id: UUID, event_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    event = (await db.execute(select(WorldEvent).where(WorldEvent.id == event_id, WorldEvent.world_id == world_id))).scalar_one_or_none()
    if not event:
        raise HTTPException(404, "Event not found")
    await db.delete(event)
    await db.commit()


@router.get("/worlds/{world_id}/mirror", response_model=MirrorRead)
async def pattern_mirror(world_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    entries = (await db.execute(select(Entry).where(Entry.owner_id == user.id, Entry.world_id == world_id, Entry.is_archived.is_(False)))).scalars().all()
    stop = set("about after again before could every first from have into just like more most other some that their them then there these they this through time very were what when where which while will with would your".split())
    frequency = Counter()
    for entry in entries:
        frequency.update(set(word for word in re.findall(r"[a-z]{4,}", entry.plain_text.lower()) if word not in stop))
    themes = []
    for term, count in frequency.most_common(8):
        if count < 2:
            continue
        evidence = []
        for entry in entries:
            match = re.search(rf"\b{re.escape(term)}\b", entry.plain_text, re.I)
            if match:
                start, end = max(0, match.start() - 60), min(len(entry.plain_text), match.end() + 100)
                evidence.append(Citation(entry_id=entry.id, title=entry.title, revision_number=entry.revision_number, passage=entry.plain_text[start:end], start=start, end=end).model_dump(mode="json"))
        themes.append({"term": term, "entries": count, "evidence": evidence[:3]})
    types = Counter(entry.entry_type.value for entry in entries)
    neglected = [kind.value for kind in EntryType if not types[kind.value]]
    rows = (await db.execute(select(Activity.created_at).where(Activity.owner_id == user.id, Activity.world_id == world_id, Activity.created_at >= datetime.now(timezone.utc) - timedelta(days=30), Activity.words_delta > 0))).scalars().all()
    return MirrorRead(themes=themes, entry_types=dict(types), neglected_types=neglected, writing_days=len(set(date.date() for date in rows)), exercise=f"Write a short {neglected[0].replace('_', ' ')} entry connected to an existing page." if neglected else "Revisit a recurring word and write one scene where its meaning changes.")


@router.get("/worlds/{world_id}/retrieve", response_model=SearchRead)
async def retrieve(world_id: UUID, q: str = Query(min_length=1, max_length=2000), db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user), canon_only: bool = False):
    await owned_world(world_id, user, db)
    filters = [Entry.world_id == world_id, Entry.owner_id == user.id, Entry.is_archived.is_(False)]
    if canon_only:
        try:
            provider = get_embedding_provider()
        except ProviderUnavailable:
            return SearchRead(passages=[], message="Configure OpenAI embeddings, then embed your canon entries to chat with this world.")
        filters.extend([Entry.status == CanonStatus.CANON, fresh_embedding(provider)])
    query = func.plainto_tsquery("simple", q)
    document = func.to_tsvector("simple", Entry.plain_text)
    entries = (await db.execute(select(Entry).where(*filters, document.op("@@")(query)).order_by(func.ts_rank(document, query).desc()).limit(12))).scalars().all()
    ranked = {}
    terms = set(re.findall(r"\w+", q.lower()))
    for rank, entry in enumerate(entries):
        chunks = chunk_text(entry.plain_text)
        if not chunks:
            continue
        best = max(chunks, key=lambda chunk: len(terms & set(re.findall(r"\w+", chunk["content"].lower()))))
        ranked[entry.id] = [1 / (60 + rank), Citation(entry_id=entry.id, title=entry.title, revision_number=entry.revision_number, passage=best["content"], start=best["start"], end=best["end"])]
    semantic = False
    message = "Exact passages from your notebook; these are source evidence, not a generated answer."
    try:
        provider = get_embedding_provider()
        vector = (await asyncio.wait_for(provider.embed([q], query=True), timeout=30))[0]
        rows = (await db.execute(select(EmbeddingChunk, Entry).join(Entry, Entry.id == EmbeddingChunk.entry_id).join(Revision, Revision.id == EmbeddingChunk.revision_id).where(EmbeddingChunk.owner_id == user.id, EmbeddingChunk.world_id == world_id, Entry.owner_id == user.id, Entry.world_id == world_id, Entry.is_archived.is_(False), *([Entry.status == CanonStatus.CANON] if canon_only else []), EmbeddingChunk.is_stale.is_(False), Revision.number == Entry.revision_number, EmbeddingChunk.provider == provider.name, EmbeddingChunk.model == provider.model, EmbeddingChunk.dimensions == provider.dimensions, *([] if canon_only else [EmbeddingChunk.embedding.cosine_distance(vector) < 0.45])).order_by(EmbeddingChunk.embedding.cosine_distance(vector)).limit(12))).all()
        semantic = True
        for rank, (chunk, entry) in enumerate(rows):
            if entry.plain_text[chunk.source_start:chunk.source_end] != chunk.content:
                continue
            citation = Citation(entry_id=entry.id, title=entry.title, revision_number=entry.revision_number, passage=chunk.content, start=chunk.source_start, end=chunk.source_end)
            if entry.id in ranked:
                ranked[entry.id][0] += 1 / (60 + rank)
            else:
                ranked[entry.id] = [1 / (60 + rank), citation]
    except ProviderUnavailable:
        message += " Semantic search is not configured."
    except Exception:
        message += " Semantic search is temporarily unavailable; text search was used."
    passages = [item[1] for item in sorted(ranked.values(), key=lambda item: item[0], reverse=True)[:8]]
    if not passages:
        message = "The notebook does not contain enough matching evidence to answer this question."
    return SearchRead(passages=passages, message=message, semantic_search=semantic)


def fresh_embedding(provider):
    return select(EmbeddingChunk.id).join(Revision, Revision.id == EmbeddingChunk.revision_id).where(
        EmbeddingChunk.entry_id == Entry.id, EmbeddingChunk.owner_id == Entry.owner_id,
        EmbeddingChunk.world_id == Entry.world_id, EmbeddingChunk.is_stale.is_(False),
        Revision.number == Entry.revision_number, EmbeddingChunk.provider == provider.name,
        EmbeddingChunk.model == provider.model, EmbeddingChunk.dimensions == provider.dimensions,
    ).correlate(Entry).exists()


@router.get("/worlds/{world_id}/chat-status", response_model=ChatStatus)
async def world_chat_status(world_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    entries = (await db.execute(select(Entry).where(Entry.world_id == world_id, Entry.owner_id == user.id, Entry.status == CanonStatus.CANON, Entry.is_archived.is_(False)))).scalars().all()
    ready_ids = []
    try:
        provider = get_embedding_provider()
        ready_ids = list((await db.execute(select(Entry.id).where(Entry.world_id == world_id, Entry.owner_id == user.id, Entry.status == CanonStatus.CANON, Entry.is_archived.is_(False), fresh_embedding(provider)))).scalars().all())
    except ProviderUnavailable:
        pass
    return ChatStatus(canon_entries=len(entries), embedded_entries=len(ready_ids), ready_entry_ids=ready_ids, embeddings_configured=embedding_ready(), generation_configured=generation_ready())


@router.post("/entries/{entry_id}/embed", response_model=WorkflowRead, status_code=202)
async def embed_entry(entry_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    entry = await owned_entry(entry_id, user, db, lock=True)
    if entry.is_archived or not entry.plain_text.strip():
        raise HTTPException(422, "Choose a nonempty, active entry to embed")
    try:
        run = await queue_embedding(db, user, entry)
    except ProviderUnavailable as error:
        raise HTTPException(503, str(error))
    if run.status in {"failed", "cancelled"}:
        run.status, run.error, run.attempts = "queued", None, 0
        run.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(run)
    return run


@router.post("/worlds/{world_id}/chat", response_model=AnswerRead)
async def chat_world(world_id: UUID, payload: ChatCreate, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    # The client history is conversational context, never source evidence.
    prior = [item.content for item in payload.history[-4:] if item.role == "user"]
    context = " ".join(prior)[-600:]
    retrieval_query = (context + " " + payload.question).strip()[-2000:]
    result = await retrieve(world_id, retrieval_query, db, user, canon_only=True)
    if not result.passages:
        return AnswerRead(**{**result.model_dump(), "message": "I couldn't find matching evidence in your currently embedded canon. Mark entries Canon, wait for embedding, or use Embed this after editing."})
    try:
        report = await synthesize(payload.question, [{"id": index + 1, "title": citation.title, "text": citation.passage} for index, citation in enumerate(result.passages)], history=[item.model_dump() for item in payload.history], notebook=True)
    except ProviderUnavailable as error:
        raise HTTPException(503, str(error))
    except Exception:
        raise HTTPException(502, "The answer could not be verified against your canon. Please try again.")
    return AnswerRead(**{**result.model_dump(), "message": "Generated from current canon entries in this world. Check the cited passages."}, report=report)


@router.post("/worlds/{world_id}/answer", response_model=AnswerRead)
async def answer_notebook(world_id: UUID, payload: AnswerCreate, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    result = await retrieve(world_id, payload.question, db, user)
    if not result.passages:
        return AnswerRead(**result.model_dump())
    try:
        report = await synthesize(payload.question, [{"id": index + 1, "title": citation.title, "text": citation.passage} for index, citation in enumerate(result.passages)])
    except ProviderUnavailable as error:
        raise HTTPException(503, str(error))
    except Exception:
        raise HTTPException(502, "The generated answer could not be validated against its sources. Your notebook is unchanged; retry or use Find evidence.")
    return AnswerRead(**{**result.model_dump(), "message": "Generated from the cited notebook passages. Check the supporting quotes; synthesis can still be mistaken."}, report=report)


@router.post("/entries/{entry_id}/analyze", response_model=WorkflowRead, status_code=202)
async def analyze_entry(entry_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    entry = await owned_entry(entry_id, user, db)
    if entry.is_archived:
        raise HTTPException(422, "Cannot analyze an archived entry")
    try:
        provider = get_embedding_provider()
    except ProviderUnavailable as error:
        raise HTTPException(503, str(error))
    generation_model = settings.GENERATION_MODEL if generation_ready() else None
    data = {"revision_number": entry.revision_number, "provider": provider.name, "model": provider.model, "dimensions": provider.dimensions, "generation_model": generation_model}
    return await enqueue(db, user, entry.world_id, entry.id, "analysis", f"analysis:{entry.id}:{entry.revision_number}:{provider.name}:{provider.model}:{provider.dimensions}:{generation_model}", data)


@router.post("/worlds/{world_id}/reembed", response_model=list[WorkflowRead], status_code=202)
async def reembed_world(world_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    entries = (await db.execute(select(Entry).where(Entry.world_id == world_id, Entry.owner_id == user.id, Entry.is_archived.is_(False)))).scalars().all()
    return [await analyze_entry(entry.id, db, user) for entry in entries]


@router.get("/worlds/{world_id}/workflows", response_model=list[WorkflowRead])
async def list_workflows(world_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    return (await db.execute(select(WorkflowRun).where(WorkflowRun.world_id == world_id, WorkflowRun.owner_id == user.id).order_by(WorkflowRun.created_at.desc()).limit(50))).scalars().all()


@router.post("/workflows/{run_id}/{action}", response_model=WorkflowRead)
async def control_workflow(run_id: UUID, action: str, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    run = (await db.execute(select(WorkflowRun).where(WorkflowRun.id == run_id, WorkflowRun.owner_id == user.id).with_for_update())).scalar_one_or_none()
    if not run:
        raise HTTPException(404, "Workflow not found")
    if action == "cancel" and run.status in {"queued", "running"}:
        run.status = "cancelled"
    elif action == "retry" and run.status in {"failed", "cancelled"}:
        run.status, run.error, run.attempts = "queued", None, 0
    else:
        raise HTTPException(422, "This workflow cannot perform that action")
    if run.kind == "research":
        brief = await db.get(ResearchBrief, UUID(run.input_data["brief_id"]))
        if brief and brief.owner_id == user.id:
            brief.status = "cancelled" if run.status == "cancelled" else "queued"
    await db.commit()
    await db.refresh(run)
    return run


@router.get("/entries/{entry_id}/suggestions", response_model=list[SuggestionRead])
async def list_suggestions(entry_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    entry = await owned_entry(entry_id, user, db)
    rows = (await db.execute(select(ConnectionSuggestion, Entry).join(Entry, Entry.id == ConnectionSuggestion.target_entry_id).where(ConnectionSuggestion.source_entry_id == entry.id, ConnectionSuggestion.owner_id == user.id, ConnectionSuggestion.is_stale.is_(False), Entry.is_archived.is_(False)))).all()
    return [suggestion for suggestion, target in rows if {evidence.get("entry_id"): evidence.get("revision_number") for evidence in suggestion.evidence} == {str(entry.id): entry.revision_number, str(target.id): target.revision_number}]


@router.post("/suggestions/{suggestion_id}/accept", response_model=RelationshipRead)
async def accept_suggestion(suggestion_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    suggestion = (await db.execute(select(ConnectionSuggestion).where(ConnectionSuggestion.id == suggestion_id, ConnectionSuggestion.owner_id == user.id))).scalar_one_or_none()
    if not suggestion or suggestion.is_stale or suggestion.status != "suggested":
        raise HTTPException(409, "Suggestion is unavailable, stale, or already accepted")
    locked = {}
    for page_id in sorted([suggestion.source_entry_id, suggestion.target_entry_id], key=str):
        locked[page_id] = await owned_entry(page_id, user, db, lock=True)
    source, target = locked[suggestion.source_entry_id], locked[suggestion.target_entry_id]
    suggestion = (await db.execute(select(ConnectionSuggestion).where(ConnectionSuggestion.id == suggestion_id, ConnectionSuggestion.owner_id == user.id).with_for_update().execution_options(populate_existing=True))).scalar_one()
    if suggestion.is_stale or suggestion.status != "suggested":
        raise HTTPException(409, "Suggestion changed; reload before accepting")
    evidence_revisions = {evidence.get("entry_id"): evidence.get("revision_number") for evidence in suggestion.evidence}
    if evidence_revisions != {str(source.id): source.revision_number, str(target.id): target.revision_number}:
        raise HTTPException(409, "Suggestion refers to an old revision")
    if source.is_archived or target.is_archived:
        raise HTTPException(409, "Suggestion refers to an archived entry")
    relationship = Relationship(world_id=source.world_id, source_entry_id=source.id, target_entry_id=target.id, relationship_type="related to", note="Accepted from an evidence-backed connection suggestion")
    suggestion.status = "accepted"
    db.add(relationship)
    await db.commit()
    await db.refresh(relationship)
    return relationship


@router.post("/worlds/{world_id}/research", response_model=ResearchRead, status_code=201)
async def draft_research(world_id: UUID, payload: ResearchCreate, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    if payload.entry_id:
        entry = await owned_entry(payload.entry_id, user, db)
        if entry.world_id != world_id or entry.is_archived or (payload.selected_passage and payload.selected_passage not in entry.plain_text):
            raise HTTPException(422, "Choose an active page and an existing passage in this world")
    elif payload.selected_passage:
        raise HTTPException(422, "A selected passage must belong to a page")
    if len(payload.question.strip()) < 3:
        raise HTTPException(422, "Enter a research topic or question")
    brief = ResearchBrief(world_id=world_id, owner_id=user.id, **{**payload.model_dump(), "question": payload.question.strip()}, status="draft")
    db.add(brief)
    await db.commit()
    await db.refresh(brief)
    return brief


@router.get("/worlds/{world_id}/research", response_model=list[ResearchRead])
async def list_research(world_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    return (await db.execute(select(ResearchBrief).where(ResearchBrief.world_id == world_id, ResearchBrief.owner_id == user.id).order_by(ResearchBrief.created_at.desc()))).scalars().all()


@router.post("/research/{brief_id}/approve", response_model=WorkflowRead, status_code=202)
async def approve_research(brief_id: UUID, payload: ResearchApproval, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    brief = (await db.execute(select(ResearchBrief).where(ResearchBrief.id == brief_id, ResearchBrief.owner_id == user.id).with_for_update())).scalar_one_or_none()
    if not brief:
        raise HTTPException(404, "Research draft not found")
    if not payload.approved:
        raise HTTPException(422, "Explicit approval is required before contacting a search provider")
    if brief.status not in {"draft", "failed"}:
        raise HTTPException(409, "This research is already approved")
    if not settings.TAVILY_API_KEY:
        raise HTTPException(503, "Set TAVILY_API_KEY to enable external research. Your draft remains private.")
    if len(payload.question.strip()) < 3:
        raise HTTPException(422, "Enter a research topic or question")
    if brief.mode == "deep" and not generation_ready():
        raise HTTPException(503, "Deep research needs the generation provider as well as Tavily. Quick research remains available.")
    brief.question, brief.status = payload.question.strip(), "queued"
    await db.flush()
    return await enqueue(db, user, brief.world_id, brief.entry_id, "research", f"research:{brief.id}:{brief.question}", {"brief_id": str(brief.id), "approved_question": brief.question, "mode": brief.mode})


@router.get("/insights/providers")
async def provider_readiness(user: User = Depends(current_active_user)):
    return {"generation": generation_ready(), "research": bool(settings.TAVILY_API_KEY), "embeddings": embedding_ready()}
