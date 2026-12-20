from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.repositories.journey_repository import journey_repo
from app.schemas import DiscoverJourneyRequest, JourneyAssessment, JourneyRequest
from app.services.availability_service import availability_service
from app.services.discovery_service import discovery_service
from app.services.ml_service import ml_service
from app.services.prediction_engine import prediction_engine

router = APIRouter(prefix="/api/journeys", tags=["Journeys"])


@router.post("/discover")
def discover_journeys(req: DiscoverJourneyRequest):
    """Automatically discover direct and 1-transfer connecting trains from Source -> Destination."""
    try:
        return discovery_service.discover(
            source=req.source,
            destination=req.destination,
            journey_date=req.journey_date,
            preferred_departure=req.preferred_departure,
            transfer_min=req.transfer_min,
            max_wait_min=req.max_wait_min,
            limit=req.limit,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/availability")
def train_availability(
    train_number: str = Query(..., min_length=4, max_length=6),
    source: str = Query(..., min_length=2),
    destination: str = Query(..., min_length=2),
    journey_date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
    travel_class: str | None = Query(None),
    quota: str = Query("GN"),
):
    return availability_service.get_availability(
        train_number=train_number,
        source=source,
        destination=destination,
        journey_date=journey_date,
        travel_class=travel_class,
        quota=quota,
    )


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
