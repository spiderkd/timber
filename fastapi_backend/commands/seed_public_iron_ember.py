"""Seed and embed only the designated public fixture; never publish a private account.

python -m commands.seed_public_iron_ember [--embed]
The --embed flag authorizes OpenAI requests containing only this public sample.
No human writing activity is fabricated. No login identity is created.
"""
import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from uuid import UUID, NAMESPACE_URL, uuid5

from sqlalchemy import delete, select

from app.database import async_session_maker
from app.embeddings import chunk_text, get_embedding_provider
from app.models import Attachment, EmbeddingChunk, Entry, EntryLink, EntryType, Relationship, ResearchBrief, Revision, User, World, WorldEvent

DATASET = "iron-ember-v1"
FIXTURE = Path(__file__).parent / "data" / "iron_ember" / "world.json"
OWNER = uuid5(NAMESPACE_URL, f"hearth-and-timber:{DATASET}:public-owner")


def uid(key):
    return uuid5(NAMESPACE_URL, f"hearth-and-timber:{DATASET}:{key}")


async def seed(payload):
    world_id = UUID(payload["world"]["id"])
    async with async_session_maker() as db:
        owner = await db.get(User, OWNER)
        if owner and (owner.preferences.get("public_sample") != DATASET or owner.is_active):
            raise ValueError("Public fixture identity is not the reserved inactive sample owner")
        if not owner:
            owner = User(id=OWNER, email="public-iron-ember-sample@example.invalid", hashed_password="public-sample-no-login:" + str(uid("credential-disabled")), is_active=False, is_verified=False, is_superuser=False, preferences={"public_sample": DATASET})
            db.add(owner)
            await db.flush()
        world = await db.get(World, world_id)
        if world and world.owner_id != OWNER:
            raise ValueError("Refusing to overwrite another owner's world")
        if not world:
            db.add(World(id=world_id, owner_id=OWNER, name=payload["world"]["name"], description=payload["world"]["description"]))
            await db.flush()
        for item in payload["entries"]:
            entry_id = UUID(item["id"])
            row = await db.get(Entry, entry_id)
            if row and (row.owner_id != OWNER or row.world_id != world_id or row.import_metadata.get("sample_dataset") != DATASET):
                raise ValueError("Refusing to overwrite an unrelated entry")
            changed = not row or row.title != item["title"] or row.entry_type.value != item["entry_type"] or row.content != item["content"] or row.plain_text != item["plain_text"]
            created = datetime.fromisoformat(item["date"] + "T14:30:00+00:00")
            if not row:
                row = Entry(id=entry_id, owner_id=OWNER, world_id=world_id, title=item["title"], entry_type=EntryType(item["entry_type"]), content=item["content"], plain_text=item["plain_text"], revision_number=1, created_at=created, updated_at=created, import_metadata={"source": "public_sample", "sample_dataset": DATASET, "sample_day": item["day"], "fictional_narration": True, "story": item.get("story", {})})
                db.add(row)
                await db.flush()
            elif changed:
                row.title, row.content, row.plain_text = item["title"], item["content"], item["plain_text"]
                row.entry_type = EntryType(item["entry_type"])
                row.revision_number += 1
                await db.execute(delete(EmbeddingChunk).where(EmbeddingChunk.entry_id == row.id, EmbeddingChunk.owner_id == OWNER))
            row.import_metadata = {**row.import_metadata, "story": item.get("story", {})}
            if changed:
                db.add(Revision(entry_id=row.id, number=row.revision_number, title=row.title, content=row.content, plain_text=row.plain_text, provenance="public_sample", created_at=created if row.revision_number == 1 else datetime.now(timezone.utc)))
            await db.execute(delete(EntryLink).where(EntryLink.source_entry_id == entry_id))
            if item.get("image"):
                image = item["image"]
                image_id = uid("image:" + item["key"])
                if not await db.get(Attachment, image_id):
                    db.add(Attachment(id=image_id, entry_id=entry_id, owner_id=OWNER, provider="external", asset_id=hashlib.sha256(image["url"].encode()).hexdigest(), secure_url=image["url"], caption=image["credit"] + " — illustrative stock photograph", source_url=image["source_url"], created_at=created))
        await db.flush()
        for item in payload["entries"]:
            for target in item["related_ids"]:
                db.add(EntryLink(source_entry_id=UUID(item["id"]), target_entry_id=UUID(target), label="Related world page"))
            if item["day"] and not await db.get(WorldEvent, uid("event:"+item["key"])):
                db.add(WorldEvent(id=uid("event:"+item["key"]), world_id=world_id, entry_id=UUID(item["id"]), title=f"Day {item['day']}: {item['title']}", fictional_date=item.get("story", {}).get("in_world_date", item["date"]), sort_order=item["day"], description="Fictional story date; not real account activity."))
        for relation in payload["relationships"]:
            relation_id = UUID(relation["id"])
            current = relation["changes"][-1]
            row = await db.get(Relationship, relation_id)
            if row and row.world_id != world_id:
                raise ValueError("Refusing an unrelated relationship")
            note = f"Through Day {current['day']}: {current['status']}. {current['note']}"
            if not row:
                db.add(Relationship(id=relation_id, world_id=world_id, source_entry_id=UUID(relation["source_entry_id"]), target_entry_id=UUID(relation["target_entry_id"]), relationship_type=relation["kind"], note=note))
            else:
                row.note = note
        for item in payload["research"]:
            row = await db.get(ResearchBrief, UUID(item["id"]))
            if row and (row.owner_id != OWNER or row.world_id != world_id):
                raise ValueError("Refusing an unrelated research brief")
            sources = [{"url": payload["sources"][key]["url"], "title": payload["sources"][key]["title"], "retrieved_at": item["retrieved_at"], "excerpt": payload["sources"][key]["summary"], "fetched_text": "Curator-written source summary; open the original for full context. " + payload["sources"][key]["summary"]} for key in item["sources"]]
            if not row:
                row = ResearchBrief(id=UUID(item["id"]), owner_id=OWNER, world_id=world_id, entry_id=UUID(item["related_ids"][0]), selected_passage="", question=item["title"], status="completed", mode="quick", report=None, search_queries=[])
                db.add(row)
            row.sourced_facts = item["method"] + ".\n\n" + item["finding"]
            row.fictional_applications, row.uncertainty, row.sources = item["application"], item["uncertainty"], sources
        await db.commit()


async def embed_and_cache(payload):
    provider = get_embedding_provider()
    if provider.name != "openai" or provider.model != "text-embedding-3-small" or provider.dimensions != 1536:
        raise ValueError("Use the documented OpenAI sample embedding configuration")
    pending = []
    async with async_session_maker() as db:
        for item in payload["entries"]:
            entry = await db.get(Entry, UUID(item["id"]))
            if entry.owner_id != OWNER or entry.world_id != UUID(payload["world"]["id"]):
                raise ValueError("Sample ownership mismatch")
            revision = (await db.execute(select(Revision).where(Revision.entry_id == entry.id, Revision.number == entry.revision_number))).scalar_one()
            chunks = chunk_text(entry.plain_text)
            existing = (await db.execute(select(EmbeddingChunk).where(EmbeddingChunk.entry_id == entry.id, EmbeddingChunk.owner_id == OWNER, EmbeddingChunk.revision_id == revision.id, EmbeddingChunk.provider == provider.name, EmbeddingChunk.model == provider.model, EmbeddingChunk.dimensions == provider.dimensions, EmbeddingChunk.is_stale.is_(False)).order_by(EmbeddingChunk.chunk_index))).scalars().all()
            if len(existing) == len(chunks) and all(old.content == new["content"] and old.embedding is not None for old, new in zip(existing, chunks)):
                continue
            pending.append((entry.id, entry.revision_number, revision.id, chunks))
    flat = [chunk["content"] for _, _, _, chunks in pending for chunk in chunks]
    vectors = []
    for index in range(0, len(flat), 32):
        vectors.extend(await provider.embed(flat[index:index+32]))
    cursor = 0
    async with async_session_maker() as db:
        for entry_id, number, revision_id, chunks in pending:
            entry = (await db.execute(select(Entry).where(Entry.id == entry_id, Entry.owner_id == OWNER).with_for_update())).scalar_one()
            if entry.revision_number != number:
                raise ValueError("Sample changed during embedding")
            await db.execute(delete(EmbeddingChunk).where(EmbeddingChunk.entry_id == entry_id, EmbeddingChunk.owner_id == OWNER))
            for index, chunk in enumerate(chunks):
                db.add(EmbeddingChunk(owner_id=OWNER, world_id=entry.world_id, entry_id=entry_id, revision_id=revision_id, chunk_index=index, content=chunk["content"], source_start=chunk["start"], source_end=chunk["end"], provider=provider.name, model=provider.model, dimensions=provider.dimensions, embedding=vectors[cursor], is_stale=False))
                cursor += 1
        await db.commit()
    query_vectors = await provider.embed([item["question"] for item in payload["search_examples"]], query=True)
    async with async_session_maker() as db:
        for question, vector in zip(payload["search_examples"], query_vectors, strict=True):
            distance = EmbeddingChunk.embedding.cosine_distance(vector)
            rows = (await db.execute(select(EmbeddingChunk, Entry, distance).join(Entry, Entry.id == EmbeddingChunk.entry_id).join(Revision, Revision.id == EmbeddingChunk.revision_id).where(EmbeddingChunk.owner_id == OWNER, EmbeddingChunk.world_id == UUID(payload["world"]["id"]), Entry.owner_id == OWNER, Entry.world_id == UUID(payload["world"]["id"]), Entry.entry_type == EntryType.JOURNAL, Entry.is_archived.is_(False), Revision.number == Entry.revision_number, EmbeddingChunk.provider == provider.name, EmbeddingChunk.model == provider.model, EmbeddingChunk.dimensions == provider.dimensions, EmbeddingChunk.is_stale.is_(False)).order_by(distance).limit(30))).all()
            seen = set()
            matches = []
            for chunk, entry, value in rows:
                if entry.id in seen or entry.plain_text[chunk.source_start:chunk.source_end] != chunk.content:
                    continue
                seen.add(entry.id)
                matches.append({"entry_id": str(entry.id), "title": entry.title, "passage": chunk.content, "start": chunk.source_start, "end": chunk.source_end, "distance": round(float(value), 6)})
                if len(matches) == 6:
                    break
            question["matches"] = matches
        stored = (await db.execute(select(EmbeddingChunk).where(EmbeddingChunk.owner_id == OWNER, EmbeddingChunk.world_id == UUID(payload["world"]["id"]), EmbeddingChunk.provider == provider.name, EmbeddingChunk.model == provider.model, EmbeddingChunk.is_stale.is_(False)))).scalars().all()
        payload["embeddings"] = {"status": "completed", "provider": provider.name, "model": provider.model, "dimensions": provider.dimensions, "entries": len({row.entry_id for row in stored}), "chunks": len(stored), "cached_questions": len(query_vectors)}
    output = Path("shared-data/iron-ember-world.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"newly_embedded_chunks": len(flat), **payload["embeddings"]}


async def main(embed):
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    if payload["version"] != DATASET or payload["world"]["name"] != "Iron & Ember" or len(payload["entries"]) != 54 or payload["world"]["id"] != str(uid("world")):
        raise ValueError("Unexpected public sample fixture")
    await seed(payload)
    result = {"world": "Iron & Ember", "journals": 30, "world_notes": 24, "research": 5, "relations": 12, "scope": "dedicated inactive public fixture owner only"}
    if embed:
        result["embeddings"] = await embed_and_cache(payload)
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--embed", action="store_true")
    args = parser.parse_args()
    try:
        asyncio.run(main(args.embed))
    except Exception as error:
        print(json.dumps({"seeded": False, "error_type": type(error).__name__, "message": "Public fixture preparation stopped. Private journals were not selected for publication or embedding."}))
        raise SystemExit(1)
