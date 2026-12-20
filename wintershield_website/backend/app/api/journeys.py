from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.repositories.journey_repository import journey_repo
from app.schemas import JourneyAssessment, JourneyRequest
from app.services.ml_service import ml_service
from app.services.prediction_engine import prediction_engine

router = APIRouter(prefix="/api/journeys", tags=["Journeys"])


@router.post("/assess", response_model=JourneyAssessment)
def assess_journey(req: JourneyRequest):
    if not ml_service.loaded:
        raise HTTPException(status_code=503, detail="WinterShield ML models are currently unavailable.")
    try:
        return prediction_engine.assess_journey(req.model_dump(), mode="LIVE", persist=True)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/history")
def journey_history(limit: int = Query(25, ge=1, le=100)):
    return journey_repo.list_history(limit=limit)
