from datetime import datetime, timezone, timedelta
import hashlib
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_session
from app.embeddings import embedding_ready
from app.workflows import queue_embedding
from app.models import CanonStatus, Activity, Attachment, ConnectionSuggestion, EmbeddingChunk, Entry, EntryLink, Relationship, ResearchBrief, Revision, User, World, WorldEvent
from app.private_media import media_path
from fastapi.responses import FileResponse, Response
import httpx
from app.imagekit_media import MAX_IMAGE_BYTES, upload_private_image, delivery_url, image_type
from app.schemas import EntryCreate, EntryRead, EntryUpdate, ExportRead, LinkCreate, LinkRead, RevisionRead, WorldCreate, WorldRead
from app.schemas import ActivityRead, AttachmentCreate, AttachmentRead, RestoreRequest, WritingGoal
from app.users import current_active_user

router = APIRouter(tags=["notebook"])


async def owned_world(world_id: UUID, user: User, db: AsyncSession) -> World:
    world = (await db.execute(select(World).where(World.id == world_id, World.owner_id == user.id))).scalar_one_or_none()
    if not world:
        raise HTTPException(404, "World not found")
    return world


async def owned_entry(entry_id: UUID, user: User, db: AsyncSession, lock: bool = False) -> Entry:
    query = select(Entry).where(Entry.id == entry_id, Entry.owner_id == user.id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    entry = (await db.execute(query)).scalar_one_or_none()
    if not entry:
        raise HTTPException(404, "Entry not found")
    return entry


@router.get("/worlds", response_model=list[WorldRead])
async def list_worlds(db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    return (await db.execute(select(World).where(World.owner_id == user.id).order_by(World.updated_at.desc()))).scalars().all()


@router.post("/worlds", response_model=WorldRead, status_code=status.HTTP_201_CREATED)
async def create_world(payload: WorldCreate, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    world = World(**payload.model_dump(), owner_id=user.id)
    db.add(world)
    await db.commit()
    await db.refresh(world)
    return world


@router.get("/worlds/{world_id}/entries", response_model=list[EntryRead])
async def list_entries(world_id: UUID, q: str | None = None, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    query = select(Entry).where(Entry.world_id == world_id, Entry.owner_id == user.id, Entry.is_archived.is_(False))
    if q:
        term = f"%{q.strip()}%"
        query = query.where(or_(Entry.title.ilike(term), Entry.plain_text.ilike(term)))
    return (await db.execute(query.order_by(Entry.updated_at.desc()))).scalars().all()


@router.post("/worlds/{world_id}/entries", response_model=EntryRead, status_code=status.HTTP_201_CREATED)
async def create_entry(world_id: UUID, payload: EntryCreate, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    entry = Entry(**payload.model_dump(), world_id=world_id, owner_id=user.id, revision_number=1)
    db.add(entry)
    await db.flush()
    log_writing(entry, "", db)
    db.add(Revision(entry_id=entry.id, number=1, title=entry.title, content=entry.content, plain_text=entry.plain_text, provenance="human"))
    await sync_content_links(entry, user, db)
    if entry.status == CanonStatus.CANON and entry.plain_text.strip() and embedding_ready():
        await queue_embedding(db, user, entry)
    await db.commit()
    await db.refresh(entry)
    return entry


@router.get("/entries/{entry_id}", response_model=EntryRead)
async def get_entry(entry_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    return await owned_entry(entry_id, user, db)


@router.patch("/entries/{entry_id}", response_model=EntryRead)
async def update_entry(entry_id: UUID, payload: EntryUpdate, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    entry = await owned_entry(entry_id, user, db, lock=True)
    if payload.expected_revision is not None and payload.expected_revision != entry.revision_number:
        raise HTTPException(status_code=409, detail={"message": "This entry changed elsewhere.", "current_revision": entry.revision_number})
    values = payload.model_dump(exclude_unset=True, exclude={"expected_revision"})
    if not values:
        return entry
    changed = any(getattr(entry, key) != value for key, value in values.items())
    if not changed:
        return entry
    previous_text = entry.plain_text
    previous_status = entry.status
    for key, value in values.items():
        setattr(entry, key, value)
    entry.revision_number += 1
    log_writing(entry, previous_text, db)
    if "content" in values:
        await sync_content_links(entry, user, db)
    await db.execute(update(EmbeddingChunk).where(EmbeddingChunk.entry_id == entry.id).values(is_stale=True))
    await db.execute(update(ConnectionSuggestion).where(or_(ConnectionSuggestion.source_entry_id == entry.id, ConnectionSuggestion.target_entry_id == entry.id)).values(is_stale=True))
    if entry.is_archived:
        await db.execute(delete(EmbeddingChunk).where(EmbeddingChunk.entry_id == entry.id))
    db.add(Revision(entry_id=entry.id, number=entry.revision_number, title=entry.title, content=entry.content, plain_text=entry.plain_text, provenance="human"))
    # Only a transition to canon auto-embeds. Later edits are explicitly refreshed.
    if previous_status != CanonStatus.CANON and entry.status == CanonStatus.CANON and not entry.is_archived and entry.plain_text.strip() and embedding_ready():
        await db.flush()
        await queue_embedding(db, user, entry)
    await db.commit()
    await db.refresh(entry)
    return entry


@router.get("/entries/{entry_id}/revisions", response_model=list[RevisionRead])
async def list_revisions(entry_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_entry(entry_id, user, db)
    return (await db.execute(select(Revision).where(Revision.entry_id == entry_id).order_by(Revision.number.desc()))).scalars().all()


@router.post("/entries/{entry_id}/links", response_model=LinkRead, status_code=status.HTTP_201_CREATED)
async def create_link(entry_id: UUID, payload: LinkCreate, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    source = await owned_entry(entry_id, user, db)
    target = await owned_entry(payload.target_entry_id, user, db)
    if source.world_id != target.world_id:
        raise HTTPException(422, "Links can only be created within one world")
    existing = (await db.execute(select(EntryLink).where(EntryLink.source_entry_id == source.id, EntryLink.target_entry_id == target.id))).scalar_one_or_none()
    if existing:
        raise HTTPException(409, "Link already exists")
    link = EntryLink(source_entry_id=source.id, target_entry_id=target.id, label=payload.label)
    db.add(link)
    await db.commit()
    await db.refresh(link)
    return LinkRead(id=link.id, source_entry_id=link.source_entry_id, target_entry_id=link.target_entry_id, label=link.label, title=target.title)


@router.get("/entries/{entry_id}/backlinks", response_model=list[LinkRead])
async def backlinks(entry_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_entry(entry_id, user, db)
    rows = (await db.execute(select(EntryLink, Entry.title).join(Entry, Entry.id == EntryLink.source_entry_id).where(EntryLink.target_entry_id == entry_id, Entry.owner_id == user.id, Entry.is_archived.is_(False)))).all()
    return [LinkRead(id=link.id, source_entry_id=link.source_entry_id, target_entry_id=link.target_entry_id, label=link.label, title=title) for link, title in rows]


@router.get("/worlds/{world_id}/export", response_model=ExportRead)
async def export_world(world_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    world = await owned_world(world_id, user, db)
    entries = (await db.execute(select(Entry).where(Entry.world_id == world.id, Entry.owner_id == user.id).order_by(Entry.created_at))).scalars().all()
    ids = [entry.id for entry in entries]
    revisions = (await db.execute(select(Revision).where(Revision.entry_id.in_(ids)).order_by(Revision.entry_id, Revision.number))).scalars().all()
    rows = (await db.execute(select(EntryLink, Entry.title).join(Entry, Entry.id == EntryLink.target_entry_id).where(EntryLink.source_entry_id.in_(ids)))).all()
    attachments = (await db.execute(select(Attachment).where(Attachment.entry_id.in_(ids), Attachment.owner_id == user.id))).scalars().all()
    links = [LinkRead(id=link.id, source_entry_id=link.source_entry_id, target_entry_id=link.target_entry_id, label=link.label, title=title) for link, title in rows]
    extra = {}
    for name, model in [("relationships", Relationship), ("events", WorldEvent), ("research_briefs", ResearchBrief), ("activity", Activity), ("suggestions", ConnectionSuggestion)]:
        query = select(model).where(model.world_id == world_id)
        if hasattr(model, "owner_id"):
            query = query.where(model.owner_id == user.id)
        rows = (await db.execute(query)).scalars().all()
        extra[name] = [{column.name: getattr(row, column.name) for column in row.__table__.columns} for row in rows]
    return ExportRead(world=world, entries=entries, revisions=revisions, links=links, attachments=attachments, daily_goal=user.preferences.get("daily_goal", 300), **extra)


@router.get("/attachments/{attachment_id}/content", response_class=FileResponse)
async def attachment_content(attachment_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    image = (await db.execute(select(Attachment).where(Attachment.id == attachment_id, Attachment.owner_id == user.id, Attachment.provider.in_(["local", "imagekit"])))).scalar_one_or_none()
    if not image:
        raise HTTPException(404, "Image not found")
    await owned_entry(image.entry_id, user, db)
    if image.provider == "imagekit":
        url = delivery_url(image.asset_id, user.id)
        try:
            async with httpx.AsyncClient(timeout=30, follow_redirects=False) as client:
                async with client.stream("GET", url) as response:
                    if response.status_code != 200:
                        raise HTTPException(502, "ImageKit image temporarily unavailable")
                    chunks, size = [], 0
                    async for chunk in response.aiter_bytes():
                        size += len(chunk)
                        if size > MAX_IMAGE_BYTES:
                            raise HTTPException(502, "Image exceeds the allowed size")
                        chunks.append(chunk)
            data = b"".join(chunks)
            mime, _extension = image_type(data)
            return Response(data, media_type=mime, headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})
        except httpx.HTTPError:
            raise HTTPException(502, "ImageKit image temporarily unavailable") from None
    try:
        path = media_path(user.id, image.asset_id)
    except ValueError:
        raise HTTPException(404, "Image not found")
    if not path.is_file():
        raise HTTPException(404, "Image not found")
    return FileResponse(path, headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


def content_targets(node: dict, depth: int = 0) -> dict[UUID, str]:
    if depth > 100 or not isinstance(node, dict) or not isinstance(node.get("content", []), list) or not isinstance(node.get("marks", []), list):
        raise HTTPException(422, "Invalid editor document")
    targets = {}
    for mark in node.get("marks", []):
        if not isinstance(mark, dict) or not isinstance(mark.get("attrs", {}), dict):
            raise HTTPException(422, "Invalid editor mark")
        href = mark.get("attrs", {}).get("href", "")
        if href is None:
            continue
        if not isinstance(href, str) or not isinstance(node.get("text", ""), str):
            raise HTTPException(422, "Invalid editor link")
        if mark.get("type") == "link" and href.startswith("entry:"):
            try:
                targets[UUID(href[6:])] = node.get("text", "")[:240]
            except ValueError:
                raise HTTPException(422, "Invalid entry link")
    for child in node.get("content", []):
        targets.update(content_targets(child, depth + 1))
    return targets


async def sync_content_links(entry: Entry, user: User, db: AsyncSession, allow_archived: bool = False):
    targets = content_targets(entry.content)
    for target_id in targets:
        target = await owned_entry(target_id, user, db)
        if target.world_id != entry.world_id or (target.is_archived and not allow_archived):
            raise HTTPException(422, "Link target must be an active entry in this world")
    await db.execute(delete(EntryLink).where(EntryLink.source_entry_id == entry.id))
    for target_id, label in targets.items():
        db.add(EntryLink(source_entry_id=entry.id, target_entry_id=target_id, label=label))


def log_writing(entry: Entry, previous_text: str, db: AsyncSession):
    delta = max(0, len(entry.plain_text.split()) - len(previous_text.split()))
    if delta:
        db.add(Activity(owner_id=entry.owner_id, world_id=entry.world_id, entry_id=entry.id, action="write", words_delta=delta))


@router.get("/entries/{entry_id}/links", response_model=list[LinkRead])
async def list_links(entry_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_entry(entry_id, user, db)
    rows = (await db.execute(select(EntryLink, Entry.title).join(Entry, Entry.id == EntryLink.target_entry_id).where(EntryLink.source_entry_id == entry_id, Entry.owner_id == user.id, Entry.is_archived.is_(False)))).all()
    return [LinkRead(id=link.id, source_entry_id=link.source_entry_id, target_entry_id=link.target_entry_id, label=link.label, title=title) for link, title in rows]


@router.post("/entries/{entry_id}/revisions/{number}/restore", response_model=EntryRead)
async def restore_revision(entry_id: UUID, number: int, payload: RestoreRequest, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    entry = await owned_entry(entry_id, user, db, lock=True)
    if entry.revision_number != payload.expected_revision:
        raise HTTPException(409, "This entry changed elsewhere. Reload before restoring.")
    revision = (await db.execute(select(Revision).where(Revision.entry_id == entry_id, Revision.number == number))).scalar_one_or_none()
    if not revision:
        raise HTTPException(404, "Revision not found")
    entry.title, entry.content, entry.plain_text = revision.title, revision.content, revision.plain_text
    entry.revision_number += 1
    await sync_content_links(entry, user, db, allow_archived=True)
    await db.execute(update(EmbeddingChunk).where(EmbeddingChunk.entry_id == entry.id).values(is_stale=True))
    await db.execute(update(ConnectionSuggestion).where(or_(ConnectionSuggestion.source_entry_id == entry.id, ConnectionSuggestion.target_entry_id == entry.id)).values(is_stale=True))
    if entry.is_archived:
        await db.execute(delete(EmbeddingChunk).where(EmbeddingChunk.entry_id == entry.id))
    db.add(Revision(entry_id=entry.id, number=entry.revision_number, title=entry.title, content=entry.content, plain_text=entry.plain_text, provenance="restore"))
    await db.commit()
    await db.refresh(entry)
    return entry


@router.get("/writing-goal", response_model=WritingGoal)
async def get_writing_goal(user: User = Depends(current_active_user)):
    return WritingGoal(daily_goal=user.preferences.get("daily_goal", 300))


@router.put("/writing-goal", response_model=WritingGoal)
async def set_writing_goal(payload: WritingGoal, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    user.preferences = {**user.preferences, "daily_goal": payload.daily_goal}
    await db.commit()
    return payload


@router.get("/worlds/{world_id}/activity", response_model=list[ActivityRead])
async def writing_activity(world_id: UUID, offset_minutes: int = 0, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_world(world_id, user, db)
    if not -840 <= offset_minutes <= 840:
        raise HTTPException(422, "Invalid timezone offset")
    offset = timedelta(minutes=offset_minutes)
    today = (datetime.now(timezone.utc) + offset).date()
    start = datetime.combine(today - timedelta(days=30), datetime.min.time(), tzinfo=timezone.utc) - offset
    rows = (await db.execute(select(Activity).where(Activity.owner_id == user.id, Activity.world_id == world_id, Activity.created_at >= start, Activity.provenance == "human"))).scalars().all()
    days = {str(today - timedelta(days=index)): 0 for index in range(30, -1, -1)}
    for row in rows:
        day = str((row.created_at + offset).date())
        if day in days:
            days[day] += row.words_delta
    return [ActivityRead(date=day, words=words) for day, words in days.items()]


@router.get("/entries/{entry_id}/attachments", response_model=list[AttachmentRead])
async def list_attachments(entry_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_entry(entry_id, user, db)
    return (await db.execute(select(Attachment).where(Attachment.entry_id == entry_id, Attachment.owner_id == user.id))).scalars().all()


@router.post("/entries/{entry_id}/attachments", response_model=AttachmentRead, status_code=201)
async def create_attachment(entry_id: UUID, payload: AttachmentCreate, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_entry(entry_id, user, db)
    attachment = Attachment(entry_id=entry_id, owner_id=user.id, provider="external", asset_id=hashlib.sha256(payload.secure_url.encode()).hexdigest(), secure_url=payload.secure_url, caption=payload.caption, source_url=payload.source_url)
    db.add(attachment)
    await db.commit()
    await db.refresh(attachment)
    return attachment


@router.delete("/entries/{entry_id}/attachments/{attachment_id}", status_code=204)
async def remove_attachment(entry_id: UUID, attachment_id: UUID, db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_entry(entry_id, user, db)
    attachment = (await db.execute(select(Attachment).where(Attachment.id == attachment_id, Attachment.entry_id == entry_id, Attachment.owner_id == user.id))).scalar_one_or_none()
    if not attachment:
        raise HTTPException(404, "Attachment not found")
    await db.delete(attachment)
    await db.commit()


@router.post("/entries/{entry_id}/images", response_model=AttachmentRead, status_code=201)
async def upload_image(entry_id: UUID, file: UploadFile = File(...), caption: str | None = Form(None, max_length=4000), source_url: str | None = Form(None, max_length=2048), db: AsyncSession = Depends(get_async_session), user: User = Depends(current_active_user)):
    await owned_entry(entry_id, user, db)
    # Validate metadata before sending bytes externally.
    try:
        metadata = AttachmentCreate(secure_url="https://example.invalid/image", caption=caption or None, source_url=source_url or None)
    except ValueError:
        raise HTTPException(422, "Check the caption and source URL.") from None
    try:
        data = await file.read(MAX_IMAGE_BYTES + 1)
    finally:
        await file.close()
    path = await upload_private_image(data, user.id)
    image_id = uuid4()
    # The editor stores a stable authenticated URL, never an expiring signed URL.
    attachment = Attachment(id=image_id, entry_id=entry_id, owner_id=user.id, provider="imagekit", asset_id=path, secure_url=f"/api/attachments/{image_id}/content", caption=metadata.caption, source_url=metadata.source_url)
    db.add(attachment)
    await db.commit()
    await db.refresh(attachment)
    return attachment
