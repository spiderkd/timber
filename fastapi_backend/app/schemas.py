import uuid
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi_users import schemas
from pydantic import BaseModel, Field, model_validator

from .models import CanonStatus, EntryType


class UserRead(schemas.BaseUser[uuid.UUID]):
    pass


class UserCreate(schemas.BaseUserCreate):
    pass


class UserUpdate(schemas.BaseUserUpdate):
    pass


class WorldCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str | None = None


class WorldRead(WorldCreate):
    id: UUID
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}


class EntryCreate(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    entry_type: EntryType = EntryType.NOTE
    status: CanonStatus = CanonStatus.DRAFT
    content: dict[str, Any] = Field(default_factory=dict)
    plain_text: str = ""


class EntryUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    entry_type: EntryType | None = None
    status: CanonStatus | None = None
    content: dict[str, Any] | None = None
    plain_text: str | None = None
    is_archived: bool | None = None

    @model_validator(mode="before")
    @classmethod
    def reject_null_fields(cls, values):
        if isinstance(values, dict) and any(value is None for value in values.values()):
            raise ValueError("Update fields cannot be null")
        return values

    expected_revision: int = Field(ge=1)


class EntryRead(BaseModel):
    id: UUID
    world_id: UUID
    title: str
    entry_type: EntryType
    status: CanonStatus
    content: dict[str, Any]
    plain_text: str
    revision_number: int
    is_archived: bool
    created_at: datetime
    updated_at: datetime
    import_metadata: dict[str, Any] = Field(default_factory=dict)
    model_config = {"from_attributes": True}


class RevisionRead(BaseModel):
    id: UUID
    entry_id: UUID
    number: int
    title: str
    content: dict[str, Any]
    plain_text: str
    provenance: str
    created_at: datetime
    model_config = {"from_attributes": True}


class LinkCreate(BaseModel):
    target_entry_id: UUID
    label: str | None = Field(default=None, max_length=240)


class LinkRead(BaseModel):
    id: UUID
    source_entry_id: UUID
    target_entry_id: UUID
    label: str | None
    title: str


class ExportRead(BaseModel):
    version: int = 1
    world: WorldRead
    entries: list[EntryRead]
    revisions: list[RevisionRead] = Field(default_factory=list)
    links: list[LinkRead] = Field(default_factory=list)
    attachments: list["AttachmentRead"] = Field(default_factory=list)
    relationships: list[dict[str, Any]] = Field(default_factory=list)
    events: list[dict[str, Any]] = Field(default_factory=list)
    research_briefs: list[dict[str, Any]] = Field(default_factory=list)
    activity: list[dict[str, Any]] = Field(default_factory=list)
    suggestions: list[dict[str, Any]] = Field(default_factory=list)
    daily_goal: int = 300


class RestoreRequest(BaseModel):
    expected_revision: int = Field(ge=1)


class WritingGoal(BaseModel):
    daily_goal: int = Field(default=300, ge=1, le=100000)


class ActivityRead(BaseModel):
    date: str
    words: int


class AttachmentCreate(BaseModel):
    secure_url: str = Field(max_length=2048, pattern=r"^https://")
    caption: str | None = Field(default=None, max_length=4000)
    source_url: str | None = Field(default=None, max_length=2048, pattern=r"^https?://")
    model_config = {"extra": "forbid"}


class AttachmentRead(BaseModel):
    id: UUID
    entry_id: UUID
    provider: str
    secure_url: str
    caption: str | None
    source_url: str | None
    model_config = {"from_attributes": True}
