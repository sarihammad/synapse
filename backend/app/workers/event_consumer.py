"""Kafka consumer worker entrypoint."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from pydantic import ValidationError

from app.db import schemas
from app.db.session import SessionLocal
from app.services import embeddings, memories
from app.services.kafka_consumer import EventConsumer

logger = logging.getLogger(__name__)


async def handle_event(payload: dict[str, Any]) -> None:
    """Process consumed Kafka payload by storing event and embedding."""
    try:
        event_payload = schemas.MemoryEventCreate.model_validate(payload)
    except ValidationError:
        logger.exception("Received invalid event payload", extra={"payload": payload})
        return

    db = SessionLocal()
    try:
        event = memories.enqueue_memory_event(
            db,
            user_id=event_payload.user_id,
            source=event_payload.source,
            raw_text=event_payload.raw_text,
            metadata=event_payload.metadata,
            event_id=event_payload.event_id,
        )

        vector = await embeddings.embed_text(event.raw_text)
        vector_key = await embeddings.store_embedding(
            event_id=event.id,
            user_id=event.user_id,
            vector=vector,
            metadata={
                "source": event.source.value,
                "created_at": event.created_at.isoformat(),
            },
        )
        memories.record_memory_embedding(
            db,
            event_id=event.id,
            vector_key=vector_key,
            model_name=embeddings.get_embedding_model_name(),
        )
        logger.info("Processed event %s for user %s", event.id, event.user_id)
    except Exception:
        db.rollback()
        logger.exception("Failed to process memory event", extra={"payload": payload})
    finally:
        db.close()


async def consume_events() -> None:
    """Start the Kafka consumer loop."""
    async with EventConsumer() as consumer:
        await consumer.consume(handle_event)


def main() -> None:
    """Synchronous entrypoint for the worker process."""
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(consume_events())
    except KeyboardInterrupt:
        logger.info("Consumer interrupted")


if __name__ == "__main__":
    main()
