"""Kafka producer utilities."""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from dataclasses import dataclass
from typing import Any

from app.config import settings

try:  # pragma: no cover - optional dependency
    from aiokafka import AIOKafkaProducer
except ModuleNotFoundError as import_error:  # pragma: no cover - optional dependency
    AIOKafkaProducer = None
    _IMPORT_ERROR = import_error
else:  # pragma: no cover - optional dependency
    _IMPORT_ERROR = None

logger = logging.getLogger(__name__)


@dataclass
class EventPublisher:
    """Abstraction over the Kafka producer used for publishing events."""

    producer: Any
    topic: str

    async def publish(self, payload: dict[str, Any]) -> None:
        """Publish JSON payload to Kafka."""
        event_id = payload.get("event_id") or str(uuid.uuid4())
        payload = {**payload, "event_id": event_id}
        value = json.dumps(payload).encode("utf-8")
        await self.producer.send_and_wait(
            self.topic, value=value, key=event_id.encode("utf-8")
        )
        logger.info("Published event %s to topic %s", event_id, self.topic)


_producer_instance: EventPublisher | None = None
_producer_lock = asyncio.Lock()


async def _create_producer() -> EventPublisher:
    if AIOKafkaProducer is None:
        raise RuntimeError("aiokafka is required to publish events") from _IMPORT_ERROR
    producer = AIOKafkaProducer(bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS)
    await producer.start()
    return EventPublisher(producer=producer, topic=settings.KAFKA_INGEST_TOPIC)


async def get_event_publisher() -> EventPublisher:
    """Return a singleton event publisher instance."""
    global _producer_instance
    if _producer_instance is None:
        async with _producer_lock:
            if _producer_instance is None:
                _producer_instance = await _create_producer()
    return _producer_instance


async def shutdown_producer() -> None:
    """Shutdown the global producer instance."""
    global _producer_instance
    if _producer_instance is not None:
        await _producer_instance.producer.stop()
        _producer_instance = None
