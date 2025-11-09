"""Database models for Synapse."""
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.utils import time


class MemorySource(Enum):
    """Possible sources of memory events."""

    CODE = "code"
    JOURNAL = "journal"
    NOTE = "note"
    DECISION = "decision"
    COMMIT = "commit"
    MISC = "misc"


class SimulationMode(Enum):
    """Simulation modes."""

    FUTURE_SELF = "future_self"
    SELF_REVIEW = "self_review"
    BRAINSTORM = "brainstorm"


class User(Base):
    """Represents an end user of Synapse."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=time.utcnow, nullable=False
    )

    memory_events: Mapped[list["MemoryEvent"]] = relationship(back_populates="user")
    insights: Mapped[list["Insight"]] = relationship(back_populates="user")
    simulation_sessions: Mapped[list["SimulationSession"]] = relationship(
        back_populates="user"
    )


class MemoryEvent(Base):
    """Event representing a user memory."""

    __tablename__ = "memory_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    source: Mapped[MemorySource] = mapped_column(
        SAEnum(MemorySource, name="memory_source"), nullable=False
    )
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    meta: Mapped[dict | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=time.utcnow, nullable=False
    )
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=time.utcnow, nullable=False
    )

    user: Mapped[User] = relationship(back_populates="memory_events")
    embedding: Mapped["MemoryEmbedding | None"] = relationship(back_populates="event")


class MemoryEmbedding(Base):
    """Metadata for embeddings stored in Redis."""

    __tablename__ = "memory_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("memory_events.id"), nullable=False, unique=True
    )
    vector_key: Mapped[str] = mapped_column(String(255), nullable=False)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=time.utcnow, nullable=False
    )

    event: Mapped[MemoryEvent] = relationship(back_populates="embedding")


class Insight(Base):
    """LLM generated insight for a user."""

    __tablename__ = "insights"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    context_event_ids: Mapped[list[uuid.UUID] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=time.utcnow, nullable=False
    )

    user: Mapped[User] = relationship(back_populates="insights")


class SimulationSession(Base):
    """LLM simulation sessions."""

    __tablename__ = "simulation_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    response: Mapped[str | None] = mapped_column(Text, nullable=True)
    mode: Mapped[SimulationMode] = mapped_column(
        SAEnum(SimulationMode, name="simulation_mode"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=time.utcnow, nullable=False
    )

    user: Mapped[User] = relationship(back_populates="simulation_sessions")
