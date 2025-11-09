"""Kafka consumer utilities."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Awaitable, Callable

from app.config import settings

try:  # pragma: no cover - optional dependency
    from aiokafka import AIOKafkaConsumer
except ModuleNotFoundError as import_error:  # pragma: no cover - optional dependency
    AIOKafkaConsumer = None
    _IMPORT_ERROR = import_error
else:  # pragma: no cover - optional dependency
    _IMPORT_ERROR = None

logger = logging.getLogger(__name__)


MessageHandler = Callable[[dict[str, Any]], Awaitable[None]]


class EventConsumer:
    """Kafka consumer for memory events."""

    def __init__(self, *, group_id: str = "synapse-event-consumer") -> None:
        if AIOKafkaConsumer is None:
            raise RuntimeError("aiokafka is required to consume events") from _IMPORT_ERROR
        self._consumer = AIOKafkaConsumer(
            settings.KAFKA_INGEST_TOPIC,
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
            group_id=group_id,
            enable_auto_commit=True,
            auto_offset_reset="latest",
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        )

    async def __aenter__(self) -> "EventConsumer":
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:  # type: ignore[no-untyped-def]
        await self.stop()

    async def start(self) -> None:
        await self._consumer.start()
        logger.info("Kafka consumer started")

    async def stop(self) -> None:
        await self._consumer.stop()
        logger.info("Kafka consumer stopped")

    async def consume(self, handler: MessageHandler) -> None:
        """Continuously consume messages and delegate to handler."""
        try:
            async for msg in self._consumer:
                payload = msg.value
                logger.debug("Received Kafka message: %s", payload)
                await handler(payload)
        except asyncio.CancelledError:
            logger.info("Consumer cancellation requested")
            raise
