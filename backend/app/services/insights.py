"""Insight generation service."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Literal, Sequence
from uuid import UUID

from sqlalchemy.orm import Session

from app.db import models
from app.services import llm, memories

InsightFocus = Literal["coding_style", "decisions", "habits"]

_FOCUS_SOURCE_MAP: dict[InsightFocus, set[models.MemorySource]] = {
    "coding_style": {models.MemorySource.CODE, models.MemorySource.COMMIT},
    "decisions": {models.MemorySource.DECISION, models.MemorySource.JOURNAL},
    "habits": {models.MemorySource.NOTE, models.MemorySource.MISC, models.MemorySource.JOURNAL},
}

_DEFAULT_TOP_K = 5


@dataclass(slots=True)
class InsightResult:
    insight: models.Insight
    context_events: Sequence[models.MemoryEvent]


def _select_events(
    events: Iterable[models.MemoryEvent],
    focus: InsightFocus,
    limit: int,
) -> list[models.MemoryEvent]:
    sources = _FOCUS_SOURCE_MAP.get(focus, set())
    filtered = [event for event in events if not sources or event.source in sources]
    if len(filtered) < limit:
        # fall back to original ordering if insufficient filtered events
        return list(events)[:limit]
    return filtered[:limit]


def _build_prompt(
    *,
    focus: InsightFocus,
    events: Sequence[models.MemoryEvent],
) -> str:
    focus_title = focus.replace("_", " ").title()
    snippets = "\n".join(
        f"- Source: {event.source.value}; Text: {event.raw_text}" for event in events
    )
    return (
        f"You are an AI assistant generating insights about a user's {focus_title}. "
        f"Review the following memories and produce a concise, structured insight report "
        f"that includes patterns, strengths, and actionable recommendations.\n\n"
        f"Memories:\n{snippets}\n\n"
        "Return the insight as markdown with headings for 'Patterns', 'Strengths', and 'Opportunities'."
    )


async def generate_insight(
    db: Session,
    *,
    user_id: UUID,
    focus: InsightFocus,
    top_k: int = _DEFAULT_TOP_K,
) -> InsightResult:
    """Generate and persist an insight for the given user and focus."""
    recent_events = memories.list_recent_memory_events(db, user_id=user_id, limit=top_k * 3)
    if not recent_events:
        raise ValueError("No memory events available to generate insights")

    context_events = _select_events(recent_events, focus, top_k)

    prompt = _build_prompt(focus=focus, events=context_events)
    content = await llm.generate_completion(prompt)

    insight = models.Insight(
        user_id=user_id,
        title=f"{focus.replace('_', ' ').title()} Insight",
        content=content,
        context_event_ids=[event.id for event in context_events],
    )
    db.add(insight)
    db.commit()
    db.refresh(insight)

    return InsightResult(insight=insight, context_events=context_events)
