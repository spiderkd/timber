from datetime import datetime
from enum import Enum
from uuid import uuid4

from fastapi_users.db import SQLAlchemyBaseUserTableUUID
from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, DateTime, Enum as SAEnum, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class EntryType(str, Enum):
    JOURNAL = "journal"
    CHARACTER = "character"
    LOCATION = "location"
    FACTION = "faction"
    MAGIC_SYSTEM = "magic_system"
    NOTE = "note"


class CanonStatus(str, Enum):
    DRAFT = "draft"
    CANON = "canon"


class User(SQLAlchemyBaseUserTableUUID, Base):
    preferences: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    worlds: Mapped[list["World"]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class Timestamped:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class World(Timestamped, Base):
    __tablename__ = "worlds"
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    owner: Mapped[User] = relationship(back_populates="worlds")
    entries: Mapped[list["Entry"]] = relationship(back_populates="world", cascade="all, delete-orphan")


class Entry(Timestamped, Base):
    __tablename__ = "entries"
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    world_id: Mapped[UUID] = mapped_column(ForeignKey("worlds.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    entry_type: Mapped[EntryType] = mapped_column(SAEnum(EntryType, name="entry_type"), default=EntryType.NOTE, nullable=False)
    status: Mapped[CanonStatus] = mapped_column(SAEnum(CanonStatus, name="canon_status"), default=CanonStatus.DRAFT, nullable=False)
    content: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    plain_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    revision_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    import_metadata: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}", nullable=False)
    world: Mapped[World] = relationship(back_populates="entries")
    revisions: Mapped[list["Revision"]] = relationship(back_populates="entry", cascade="all, delete-orphan", order_by="Revision.number.desc()")


class Revision(Base):
    __tablename__ = "revisions"
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    entry_id: Mapped[UUID] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), nullable=False, index=True)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    content: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    plain_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    provenance: Mapped[str] = mapped_column(String(32), default="human", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    entry: Mapped[Entry] = relationship(back_populates="revisions")
    __table_args__ = (UniqueConstraint("entry_id", "number", name="uq_revision_entry_number"),)


class EntryLink(Base):
    __tablename__ = "entry_links"
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    source_entry_id: Mapped[UUID] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), nullable=False, index=True)
    target_entry_id: Mapped[UUID] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), nullable=False, index=True)
    label: Mapped[str | None] = mapped_column(String(240))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    __table_args__ = (UniqueConstraint("source_entry_id", "target_entry_id", name="uq_entry_link"),)


class Relationship(Base):
    __tablename__ = "relationships"
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    world_id: Mapped[UUID] = mapped_column(ForeignKey("worlds.id", ondelete="CASCADE"), nullable=False, index=True)
    source_entry_id: Mapped[UUID] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), nullable=False)
    target_entry_id: Mapped[UUID] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(80), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)


class WorldEvent(Timestamped, Base):
    __tablename__ = "events"
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    world_id: Mapped[UUID] = mapped_column(ForeignKey("worlds.id", ondelete="CASCADE"), nullable=False, index=True)
    entry_id: Mapped[UUID | None] = mapped_column(ForeignKey("entries.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    fictional_date: Mapped[str | None] = mapped_column(String(120))
    sort_order: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)


class Attachment(Timestamped, Base):
    __tablename__ = "attachments"
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    entry_id: Mapped[UUID] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), default="imagekit", nullable=False)
    asset_id: Mapped[str] = mapped_column(String(300), nullable=False)
    secure_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    caption: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(2048))


class Activity(Base):
    __tablename__ = "activity"
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    world_id: Mapped[UUID | None] = mapped_column(ForeignKey("worlds.id", ondelete="SET NULL"), index=True)
    entry_id: Mapped[UUID | None] = mapped_column(ForeignKey("entries.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    words_delta: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    provenance: Mapped[str] = mapped_column(String(32), default="human", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ResearchBrief(Timestamped, Base):
    __tablename__ = "research_briefs"
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    world_id: Mapped[UUID] = mapped_column(ForeignKey("worlds.id", ondelete="CASCADE"), nullable=False, index=True)
    entry_id: Mapped[UUID | None] = mapped_column(ForeignKey("entries.id", ondelete="SET NULL"))
    selected_passage: Mapped[str] = mapped_column(Text, nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    sourced_facts: Mapped[str | None] = mapped_column(Text)
    fictional_applications: Mapped[str | None] = mapped_column(Text)
    uncertainty: Mapped[str | None] = mapped_column(Text)
    sources: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    mode: Mapped[str] = mapped_column(String(16), default="quick", server_default="quick", nullable=False)
    report: Mapped[dict | None] = mapped_column(JSON)
    search_queries: Mapped[list] = mapped_column(JSON, default=list, server_default="[]", nullable=False)


class EmbeddingChunk(Timestamped, Base):
    __tablename__ = "embedding_chunks"
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    world_id: Mapped[UUID] = mapped_column(ForeignKey("worlds.id", ondelete="CASCADE"), nullable=False, index=True)
    entry_id: Mapped[UUID] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), nullable=False, index=True)
    revision_id: Mapped[UUID] = mapped_column(ForeignKey("revisions.id", ondelete="CASCADE"), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(String(32), default="openai", nullable=False)
    source_start: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source_end: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    dimensions: Mapped[int] = mapped_column(Integer, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(), nullable=True)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)


class WorkflowRun(Timestamped, Base):
    __tablename__ = "workflow_runs"
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    world_id: Mapped[UUID | None] = mapped_column(ForeignKey("worlds.id", ondelete="CASCADE"), index=True)
    entry_id: Mapped[UUID | None] = mapped_column(ForeignKey("entries.id", ondelete="SET NULL"), index=True)
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)
    lease_token: Mapped[UUID | None] = mapped_column(UUID(as_uuid=True))
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    input_data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    result_data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class ConnectionSuggestion(Timestamped, Base):
    __tablename__ = "connection_suggestions"
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    world_id: Mapped[UUID] = mapped_column(ForeignKey("worlds.id", ondelete="CASCADE"), nullable=False, index=True)
    source_entry_id: Mapped[UUID] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), nullable=False, index=True)
    target_entry_id: Mapped[UUID] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="suggested", nullable=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
