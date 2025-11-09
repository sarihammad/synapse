"""Semantic search service for memories."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List
from uuid import UUID

from sqlalchemy.orm import Session

from app.db import models
from app.services import embeddings, memories


@dataclass(slots=True)
class MemorySearchResult:
    """Semantic memory search result."""

    event: models.MemoryEvent
    score: float


async def search_memories(
    db: Session,
    *,
    user_id: UUID,
    query: str,
    top_k: int = 5,
) -> List[MemorySearchResult]:
    """Return memory events with similarity scores for a given query."""
    query_vector = await embeddings.embed_text(query)
    matches = await embeddings.similarity_search(
        user_id=user_id, query_vector=query_vector, top_k=top_k
    )

    results: List[MemorySearchResult] = []
    for event_id_str, score in matches:
        try:
            event_uuid = UUID(event_id_str)
        except ValueError:  # pragma: no cover - defensive
            continue
        event = memories.get_memory_event(db, event_id=event_uuid)
        if event is None:
            continue
        results.append(MemorySearchResult(event=event, score=float(score)))
    return results
