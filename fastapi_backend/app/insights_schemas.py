from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas import EntryRead, LinkRead
from app.generation import GroundedReport


class RelationshipCreate(BaseModel):
    source_entry_id: UUID
    target_entry_id: UUID
    relationship_type: str = Field(min_length=1, max_length=80)
    note: str | None = None


class RelationshipRead(RelationshipCreate):
    id: UUID
    model_config = {"from_attributes": True}


class EventCreate(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    fictional_date: str | None = Field(default=None, max_length=120)
    sort_order: float = Field(default=0, allow_inf_nan=False)
    description: str | None = None
    entry_id: UUID | None = None


class EventRead(EventCreate):
    id: UUID
    model_config = {"from_attributes": True}


class ExploreRead(BaseModel):
    entries: list[EntryRead]
    links: list[LinkRead]
    relationships: list[RelationshipRead]
    events: list[EventRead]


class Citation(BaseModel):
    entry_id: UUID
    title: str
    revision_number: int
    passage: str
    start: int
    end: int


class SearchRead(BaseModel):
    passages: list[Citation]
    message: str
    semantic_search: bool = False


class AnswerCreate(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=6000)


class ChatCreate(AnswerCreate):
    history: list[ChatMessage] = Field(default_factory=list, max_length=12)


class ChatStatus(BaseModel):
    canon_entries: int
    embedded_entries: int
    ready_entry_ids: list[UUID]
    embeddings_configured: bool
    generation_configured: bool


class AnswerRead(SearchRead):
    report: GroundedReport | None = None


class MirrorRead(BaseModel):
    themes: list[dict[str, Any]]
    entry_types: dict[str, int]
    neglected_types: list[str]
    writing_days: int
    exercise: str


class WorkflowRead(BaseModel):
    id: UUID
    entry_id: UUID | None
    kind: str
    status: str
    attempts: int
    error: str | None
    result_data: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}


class ResearchCreate(BaseModel):
    entry_id: UUID | None = None
    selected_passage: str = Field(default="", max_length=10000)
    question: str = Field(min_length=3, max_length=2000)
    mode: Literal["quick", "deep"] = "quick"


class ResearchApproval(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    approved: bool


class ResearchRead(ResearchCreate):
    id: UUID
    status: str
    sourced_facts: str | None
    fictional_applications: str | None
    uncertainty: str | None
    sources: list[dict[str, Any]]
    report: GroundedReport | None = None
    search_queries: list[str] = Field(default_factory=list)
    model_config = {"from_attributes": True}


class SuggestionRead(BaseModel):
    id: UUID
    source_entry_id: UUID
    target_entry_id: UUID
    evidence: list[dict[str, Any]]
    status: str
    model_config = {"from_attributes": True}
