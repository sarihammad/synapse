"""Events ingestion endpoints."""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_event_publisher_dependency
from app.db import schemas
from app.db.models import MemorySource
from app.services.kafka_producer import EventPublisher
from app.services import memories
from app.utils import id_generator
from app.core.errors import DependencyUnavailableError

router = APIRouter(prefix="/events", tags=["events"])


class EventIngestRequest(BaseModel):
    user_id: uuid.UUID
    source: MemorySource
    raw_text: str
    metadata: dict[str, Any] | None = None
    event_id: uuid.UUID | None = None


class EventIngestResponse(BaseModel):
    status: str
    event_id: uuid.UUID


@router.post("/ingest", response_model=EventIngestResponse, status_code=status.HTTP_202_ACCEPTED)
async def ingest_event(
    payload: EventIngestRequest,
    publisher: EventPublisher = Depends(get_event_publisher_dependency),
) -> EventIngestResponse:
    """Validate incoming memory event and publish to Kafka."""
    event_id = payload.event_id or id_generator.generate_uuid()

    try:
        await publisher.publish(
            {
                "event_id": str(event_id),
                "user_id": str(payload.user_id),
                "source": payload.source.value,
                "raw_text": payload.raw_text,
                "metadata": payload.metadata or {},
            }
        )
    except DependencyUnavailableError as error:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(error))

    return EventIngestResponse(status="queued", event_id=event_id)


@router.get("/{event_id}", response_model=schemas.MemoryEventRead)
async def get_event(
    event_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> schemas.MemoryEventRead:
    """Retrieve a previously ingested event."""
    event = memories.get_memory_event(db, event_id=event_id)
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
    return schemas.MemoryEventRead.model_validate(event)
