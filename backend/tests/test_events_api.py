"""Tests for the events API."""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient

from app.api.deps import get_db, get_event_publisher_dependency
from app.main import app as fastapi_app
from app.core.errors import DependencyUnavailableError


class DummyPublisher:
    def __init__(self, should_fail: bool = False) -> None:
        self.published_payload: dict | None = None
        self.should_fail = should_fail

    async def publish(self, payload: dict) -> None:
        if self.should_fail:
            raise DependencyUnavailableError("Kafka unavailable")
        self.published_payload = payload

    @staticmethod
    async def failing_publish(payload: dict) -> None:  # pragma: no cover - helper
        raise DependencyUnavailableError("Kafka unavailable")


class DummySession:
    """Minimal stub for SQLAlchemy Session."""

    def get(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        return None

    def close(self) -> None:  # pragma: no cover - interface compatibility
        pass


@pytest.mark.asyncio
async def test_ingest_event_returns_queued() -> None:
    publisher = DummyPublisher()

    fastapi_app.dependency_overrides[get_event_publisher_dependency] = lambda: publisher

    try:
        async with AsyncClient(app=fastapi_app, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/events/ingest",
                json={
                    "user_id": str(uuid.uuid4()),
                    "source": "code",
                    "raw_text": "Refactored data processing pipeline",
                    "metadata": {"repo": "synapse", "path": "backend/app/main.py"},
                },
            )

        assert response.status_code == 202
        data = response.json()
        assert data["status"] == "queued"
        assert uuid.UUID(data["event_id"])  # validates format
        assert publisher.published_payload is not None
        assert publisher.published_payload["source"] == "code"
    finally:
        fastapi_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_ingest_event_returns_503() -> None:
    failing_publisher = DummyPublisher(should_fail=True)

    async def publisher_dependency() -> DummyPublisher:
        return failing_publisher

    fastapi_app.dependency_overrides[get_event_publisher_dependency] = publisher_dependency

    try:
        async with AsyncClient(app=fastapi_app, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/events/ingest",
                json={
                    "user_id": str(uuid.uuid4()),
                    "source": "code",
                    "raw_text": "...",
                },
            )

        assert response.status_code == 503
        assert failing_publisher.published_payload is None
    finally:
        fastapi_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_get_event_not_found_returns_404() -> None:
    fastapi_app.dependency_overrides[get_db] = lambda: DummySession()

    try:
        async with AsyncClient(app=fastapi_app, base_url="http://test") as client:
            response = await client.get(f"/api/v1/events/{uuid.uuid4()}")

        assert response.status_code == 404
    finally:
        fastapi_app.dependency_overrides.clear()
