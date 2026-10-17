"""Transactional workflow queue shared by notebook writes and AI routes."""
import hashlib
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from app.models import WorkflowRun
from app.embeddings import get_embedding_provider


async def enqueue(db, user, world_id, entry_id, kind, key, data, *, commit=True):
    key = hashlib.sha256(f"{user.id}:{key}".encode()).hexdigest()
    await db.execute(insert(WorkflowRun).values(owner_id=user.id, world_id=world_id, entry_id=entry_id, kind=kind, idempotency_key=key, input_data=data, status="queued", attempts=0, result_data={}).on_conflict_do_nothing(index_elements=["idempotency_key"]))
    if commit:
        await db.commit()
    else:
        await db.flush()
    return (await db.execute(select(WorkflowRun).where(WorkflowRun.idempotency_key == key, WorkflowRun.owner_id == user.id))).scalar_one()


async def queue_embedding(db, user, entry):
    provider = get_embedding_provider()
    data = {"revision_number": entry.revision_number, "provider": provider.name, "model": provider.model, "dimensions": provider.dimensions, "generation_model": None}
    return await enqueue(db, user, entry.world_id, entry.id, "analysis", f"analysis:{entry.id}:{entry.revision_number}:{provider.name}:{provider.model}:{provider.dimensions}:None", data, commit=False)
