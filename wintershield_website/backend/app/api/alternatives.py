from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas import AlternativesRequest, AlternativesResponse
from app.services.alternative_service import alternative_service

router = APIRouter(prefix="/api/journeys", tags=["Alternatives"])


@router.post("/alternatives", response_model=AlternativesResponse)
def journey_alternatives(req: AlternativesRequest):
    try:
        return alternative_service.find_alternatives(req.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
