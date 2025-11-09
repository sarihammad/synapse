"""Tests for insights and simulations services."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.db import models
from app.services import insights as insights_service
from app.services import llm
from app.services import search as search_service
from app.services import simulations as simulations_service


class DummySession:
    def __init__(self) -> None:
        self.added: list[object] = []

    def add(self, obj: object) -> None:
        self.added.append(obj)

    def commit(self) -> None:  # pragma: no cover - no-op
        pass

    def refresh(self, obj: object) -> None:  # pragma: no cover - no-op
        pass


def _memory_event(user_id: uuid.UUID, source: models.MemorySource, text: str) -> models.MemoryEvent:
    now = datetime.now(timezone.utc)
    return models.MemoryEvent(
        id=uuid.uuid4(),
        user_id=user_id,
        source=source,
        raw_text=text,
        meta={"source": source.value},
        created_at=now,
        ingested_at=now,
    )


@pytest.mark.asyncio
async def test_generate_insight(monkeypatch: pytest.MonkeyPatch) -> None:
    user_id = uuid.uuid4()
    db = DummySession()

    events = [
        _memory_event(user_id, models.MemorySource.CODE, "Refactored module to be cleaner"),
        _memory_event(user_id, models.MemorySource.COMMIT, "Adopted tests for performance"),
    ]

    monkeypatch.setattr(
        insights_service.memories,
        "list_recent_memory_events",
        lambda db, user_id, limit: events,  # type: ignore[unused-argument]
    )

    async def fake_generate_completion(prompt: str) -> str:
        assert "Patterns" in prompt
        return "# Patterns\n- Clean code"

    monkeypatch.setattr(llm, "generate_completion", fake_generate_completion)

    result = await insights_service.generate_insight(
        db,
        user_id=user_id,
        focus="coding_style",
    )

    assert isinstance(result.insight, models.Insight)
    assert result.insight.user_id == user_id
    assert result.insight.context_event_ids
    assert "Patterns" in result.insight.content
    assert db.added  # insight persisted


@pytest.mark.asyncio
async def test_simulate_future_self(monkeypatch: pytest.MonkeyPatch) -> None:
    user_id = uuid.uuid4()
    db = DummySession()

    event = _memory_event(user_id, models.MemorySource.NOTE, "Prefers deliberate planning")
    search_result = search_service.MemorySearchResult(event=event, score=0.42)

    async def fake_search_memories(db, user_id, query, top_k):
        return [search_result]

    async def fake_completion(prompt: str) -> str:
        assert "Next Steps" in prompt
        return "# Recommendation\n- Take the strategic offer"

    monkeypatch.setattr(search_service, "search_memories", fake_search_memories)
    monkeypatch.setattr(llm, "generate_completion", fake_completion)

    result = await simulations_service.simulate_future_self(
        db,
        user_id=user_id,
        prompt="Evaluate job offers",
    )

    assert isinstance(result.session, models.SimulationSession)
    assert result.session.user_id == user_id
    assert result.session.mode == models.SimulationMode.FUTURE_SELF
    assert "Recommendation" in (result.session.response or "")
    assert result.context_events[0].raw_text == event.raw_text
    assert db.added
