"""Database CRUD operations."""
from __future__ import annotations

import uuid
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models


def get_user(db: Session, user_id: uuid.UUID) -> models.User | None:
    """Fetch a user by id."""
    return db.get(models.User, user_id)


def create_user(db: Session, *, display_name: str, email: str | None = None) -> models.User:
    """Create a new user."""
    user = models.User(display_name=display_name, email=email)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_memory_event(db: Session, event_id: uuid.UUID) -> models.MemoryEvent | None:
    """Fetch a memory event by id."""
    return db.get(models.MemoryEvent, event_id)


def list_memory_events_for_user(
    db: Session, *, user_id: uuid.UUID, limit: int = 50
) -> Sequence[models.MemoryEvent]:
    """List recent memory events for a user."""
    stmt = (
        select(models.MemoryEvent)
        .where(models.MemoryEvent.user_id == user_id)
        .order_by(models.MemoryEvent.created_at.desc())
        .limit(limit)
    )
    return db.execute(stmt).scalars().all()
