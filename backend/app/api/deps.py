"""Common FastAPI dependencies."""
from __future__ import annotations

from collections.abc import Generator

from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.services.kafka_producer import EventPublisher, get_event_publisher


def get_db() -> Generator[Session, None, None]:
    """Provide a transactional database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


async def get_event_publisher_dependency() -> EventPublisher:
    """Resolve the Kafka event publisher dependency."""
    return await get_event_publisher()
