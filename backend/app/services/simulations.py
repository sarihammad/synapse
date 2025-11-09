"""Simulation services."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
from uuid import UUID

from sqlalchemy.orm import Session

from app.db import models
from app.services import llm, search

_DEFAULT_TOP_K = 5


@dataclass(slots=True)
class SimulationResult:
    session: models.SimulationSession
    context_events: Sequence[models.MemoryEvent]


def _build_prompt(
    *,
    prompt: str,
    context_events: Sequence[models.MemoryEvent],
) -> str:
    context_lines = "\n".join(
        f"- ({event.source.value}) {event.raw_text}" for event in context_events
    )
    return (
        "You are the future self of this user. Given the following representative memories, "
        "respond to the user's question with empathetic, strategic guidance. Reference relevant "
        "memories when offering advice.\n\n"
        f"Memories:\n{context_lines}\n\n"
        f"User Prompt: {prompt}\n\n"
        "Provide a thoughtful response with sections for 'Recommendation', 'Rationale', and 'Next Steps'."
    )


async def simulate_future_self(
    db: Session,
    *,
    user_id: UUID,
    prompt: str,
    top_k: int = _DEFAULT_TOP_K,
) -> SimulationResult:
    """Run a future-self simulation and persist the session."""
    matches = await search.search_memories(db, user_id=user_id, query=prompt, top_k=top_k)
    context_events = [match.event for match in matches]

    prompt_text = _build_prompt(prompt=prompt, context_events=context_events)
    response = await llm.generate_completion(prompt_text)

    session = models.SimulationSession(
        user_id=user_id,
        prompt=prompt,
        response=response,
        mode=models.SimulationMode.FUTURE_SELF,
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    return SimulationResult(session=session, context_events=context_events)
