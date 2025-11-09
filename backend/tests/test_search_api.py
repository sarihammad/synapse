"""Tests for semantic search API."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from httpx import AsyncClient

from app.api.deps import get_db
from app.db.models import MemorySource
from app.main import app as fastapi_app
from app.services import embeddings, memories


class DummySession:
    def close(self) -> None:  # pragma: no cover - compatibility
        pass


class DummyEvent:
    def __init__(self, event_id: uuid.UUID, user_id: uuid.UUID) -> None:
        self.id = event_id
        self.user_id = user_id
        self.source = MemorySource.CODE
        self.raw_text = "Refactored data pipeline"
        self.meta: dict[str, str] | None = {"repo": "synapse"}
        now = datetime.now(timezone.utc)
        self.created_at = now
        self.ingested_at = now


@pytest.mark.asyncio
async def test_search_memories_returns_results(monkeypatch: pytest.MonkeyPatch) -> None:
    user_id = uuid.uuid4()
    event_id = uuid.uuid4()
    event = DummyEvent(event_id, user_id)

    fastapi_app.dependency_overrides[get_db] = lambda: DummySession()

    async def fake_embed_text(query: str) -> list[float]:
        assert query == "How do I refactor?"
        return [0.1, 0.2]

    async def fake_similarity_search(*, user_id: uuid.UUID, query_vector: list[float], top_k: int):
        assert user_id == user_id_input
        assert query_vector == [0.1, 0.2]
        assert top_k == 3
        return [(str(event_id), 0.1234)]

    def fake_get_memory_event(db, *, event_id: uuid.UUID):
        assert db.__class__ is DummySession
        if event_id == event.id:
            return event
        return None

    user_id_input = user_id

    monkeypatch.setattr(embeddings, "embed_text", fake_embed_text)
    monkeypatch.setattr(embeddings, "similarity_search", fake_similarity_search)
    monkeypatch.setattr(memories, "get_memory_event", fake_get_memory_event)

    try:
        async with AsyncClient(app=fastapi_app, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/search/memories",
                json={"user_id": str(user_id), "query": "How do I refactor?", "top_k": 3},
            )

        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert len(data["results"]) == 1
        result = data["results"][0]
        assert pytest.approx(result["score"], rel=1e-6) == 0.1234
        assert result["event"]["id"] == str(event_id)
        assert result["event"]["metadata"] == {"repo": "synapse"}
    finally:
        fastapi_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_search_memories_returns_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    fastapi_app.dependency_overrides[get_db] = lambda: DummySession()

    async def fake_embed_text(query: str) -> list[float]:
        return [0.1]

    async def fake_similarity_search(*, user_id: uuid.UUID, query_vector: list[float], top_k: int):
        return []

    monkeypatch.setattr(embeddings, "embed_text", fake_embed_text)
    monkeypatch.setattr(embeddings, "similarity_search", fake_similarity_search)

    try:
        async with AsyncClient(app=fastapi_app, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/search/memories",
                json={"user_id": str(uuid.uuid4()), "query": "none"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["results"] == []
    finally:
        fastapi_app.dependency_overrides.clear()
