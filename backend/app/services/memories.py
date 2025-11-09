"""Memory event service layer."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.db import crud, models
from app.utils import id_generator, time


def enqueue_memory_event(
    db: Session,
    *,
    user_id: uuid.UUID,
    source: models.MemorySource,
    raw_text: str,
    metadata: dict[str, Any] | None,
    event_id: uuid.UUID | None = None,
) -> models.MemoryEvent:
    """Create a memory event record immediately.

    This is primarily used by the background worker; the HTTP API only queues events.
    """

    event = models.MemoryEvent(
        id=event_id or id_generator.generate_uuid(),
        user_id=user_id,
        source=source,
        raw_text=raw_text,
        meta=metadata,
        created_at=time.utcnow(),
        ingested_at=time.utcnow(),
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def get_memory_event(db: Session, *, event_id: uuid.UUID) -> models.MemoryEvent | None:
    """Retrieve a memory event by identifier."""
    return crud.get_memory_event(db, event_id)


def list_recent_memory_events(
    db: Session, *, user_id: uuid.UUID, limit: int = 50
) -> list[models.MemoryEvent]:
    """Return recent memory events for a user."""
    events = crud.list_memory_events_for_user(db, user_id=user_id, limit=limit)
    return list(events)


def record_memory_embedding(
    db: Session,
    *,
    event_id: uuid.UUID,
    vector_key: str,
    model_name: str,
) -> models.MemoryEmbedding:
    """Persist a memory embedding record in the database."""
    embedding = models.MemoryEmbedding(
        event_id=event_id,
        vector_key=vector_key,
        model_name=model_name,
    )
    db.add(embedding)
    db.commit()
    db.refresh(embedding)
    return embedding
