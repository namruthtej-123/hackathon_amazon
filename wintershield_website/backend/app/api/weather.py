from __future__ import annotations

from fastapi import APIRouter

from app.schemas import WeatherSegmentRequest, WeatherSegmentResponse
from app.services.weather_service import weather_service

router = APIRouter(prefix="/api/weather", tags=["Weather"])


@router.post("/segment", response_model=WeatherSegmentResponse)
def weather_segment(req: WeatherSegmentRequest):
    pts = [p.model_dump() for p in req.points]
    enriched = weather_service.get_points_weather(pts)
    return WeatherSegmentResponse(points=enriched)
