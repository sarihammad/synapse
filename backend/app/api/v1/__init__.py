"""API v1 router."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import events, insights, search

router = APIRouter()
router.include_router(events.router)
router.include_router(search.router)
router.include_router(insights.router)


@router.get("/ping", tags=["health"])
async def ping() -> dict[str, str]:
    """Lightweight ping endpoint used in early development."""
    return {"message": "pong"}
