"""Pydantic schemas for database models."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import MemorySource, SimulationMode


class OrmModel(BaseModel):
    """Base schema enabling ORM mode."""

    model_config = ConfigDict(from_attributes=True)


class UserBase(BaseModel):
    display_name: str
    email: str | None = None


class UserCreate(UserBase):
    id: uuid.UUID | None = None


class UserRead(OrmModel, UserBase):
    id: uuid.UUID
    created_at: datetime


class MemoryEventBase(BaseModel):
    user_id: uuid.UUID
    source: MemorySource
    raw_text: str
    metadata: dict[str, Any] | None = None


class MemoryEventCreate(MemoryEventBase):
    event_id: uuid.UUID | None = Field(default=None, serialization_alias="event_id")

    model_config = ConfigDict(populate_by_name=True)


class MemoryEventRead(OrmModel, MemoryEventBase):
    id: uuid.UUID
    created_at: datetime
    ingested_at: datetime
    metadata: dict[str, Any] | None = Field(
        default=None, alias="meta", serialization_alias="metadata"
    )

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class InsightRead(OrmModel):
    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    content: str
    context_event_ids: list[uuid.UUID] | None
    created_at: datetime


class SimulationSessionRead(OrmModel):
    id: uuid.UUID
    user_id: uuid.UUID
    prompt: str
    response: str | None
    mode: SimulationMode
    created_at: datetime
