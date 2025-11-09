"""Semantic search endpoints."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.db import schemas
from app.services import search

router = APIRouter(prefix="/search", tags=["search"])


class MemorySearchRequest(BaseModel):
    user_id: UUID
    query: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)


class MemorySearchResult(BaseModel):
    score: float
    event: schemas.MemoryEventRead


class MemorySearchResponse(BaseModel):
    results: list[MemorySearchResult]


@router.post("/memories", response_model=MemorySearchResponse)
async def search_memories_endpoint(
    payload: MemorySearchRequest,
    db: Session = Depends(get_db),
) -> MemorySearchResponse:
    """Perform semantic memory search for a user query."""
    matches = await search.search_memories(
        db,
        user_id=payload.user_id,
        query=payload.query,
        top_k=payload.top_k,
    )
    results = [
        MemorySearchResult(
            score=result.score,
            event=schemas.MemoryEventRead.model_validate(result.event),
        )
        for result in matches
    ]
    return MemorySearchResponse(results=results)
