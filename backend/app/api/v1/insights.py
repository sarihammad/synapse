"""Insights and simulations endpoints."""
from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.errors import DependencyUnavailableError
from app.db import schemas
from app.services import insights as insights_service
from app.services import simulations as simulations_service

router = APIRouter(tags=["insights"])

InsightFocus = insights_service.InsightFocus


class InsightGenerateRequest(BaseModel):
    user_id: UUID
    focus: InsightFocus


class InsightGenerateResponse(BaseModel):
    insight: schemas.InsightRead
    context_event_ids: list[UUID]


@router.post("/insights/generate", response_model=InsightGenerateResponse)
async def generate_insight(
    payload: InsightGenerateRequest,
    db: Session = Depends(get_db),
) -> InsightGenerateResponse:
    try:
        result = await insights_service.generate_insight(
            db,
            user_id=payload.user_id,
            focus=payload.focus,
        )
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error))
    except DependencyUnavailableError as error:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(error))
    except RuntimeError as error:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(error))

    return InsightGenerateResponse(
        insight=schemas.InsightRead.model_validate(result.insight),
        context_event_ids=[event.id for event in result.context_events],
    )


class SimulationRequest(BaseModel):
    user_id: UUID
    prompt: str = Field(..., min_length=1)
    mode: Literal["future_self"] = "future_self"


class SimulationResponse(BaseModel):
    session: schemas.SimulationSessionRead
    context_event_ids: list[UUID]


@router.post("/simulations/future_self", response_model=SimulationResponse, tags=["simulations"])
async def simulate_future_self(
    payload: SimulationRequest,
    db: Session = Depends(get_db),
) -> SimulationResponse:
    if payload.mode != "future_self":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported simulation mode")

    try:
        result = await simulations_service.simulate_future_self(
            db,
            user_id=payload.user_id,
            prompt=payload.prompt,
        )
    except DependencyUnavailableError as error:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(error))
    except RuntimeError as error:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(error))

    return SimulationResponse(
        session=schemas.SimulationSessionRead.model_validate(result.session),
        context_event_ids=[event.id for event in result.context_events],
    )
