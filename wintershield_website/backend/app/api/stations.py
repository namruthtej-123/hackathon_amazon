from __future__ import annotations

from fastapi import APIRouter, Query

from app.repositories.train_repository import train_repo
from app.schemas import Station
from app.services.station_service import station_service

router = APIRouter(prefix="/api", tags=["Stations"])


@router.get("/stations", response_model=list[Station])
def search_stations(
    q: str = Query(..., min_length=1, max_length=60, description="Station code or name prefix"),
    limit: int = Query(10, ge=1, le=50),
):
    return station_service.search(q, limit=limit, timetable_names=train_repo.station_names)
