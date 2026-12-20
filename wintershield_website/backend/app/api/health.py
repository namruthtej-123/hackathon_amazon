from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.repositories.journey_repository import journey_repo
from app.repositories.train_repository import train_repo
from app.services.gps_service import gps_service
from app.services.ml_service import ml_service
from app.services.station_service import station_service
from app.services.ticket_ocr_service import ticket_ocr_service
from app.services.weather_service import weather_service
from app.utils.datetime_utils import iso, now_ist

router = APIRouter(prefix="/api", tags=["Health & System"])


@router.get("/health")
def health():
    datasets_ok = train_repo.timetable_loaded and station_service.loaded
    status = "ok" if (ml_service.loaded and datasets_ok) else "degraded"
    return {
        "status": status,
        "models_loaded": ml_service.loaded,
        "datasets": {
            "timetable": train_repo.timetable_loaded,
            "stations": station_service.loaded,
            "history": train_repo.history_loaded,
            "geometry": gps_service.loaded,
        },
        "server_time": iso(now_ist()),
    }


@router.get("/system/status")
def system_status():
    return {
        "mode": "LIVE",
        "live_railway_feed": False,
        "ocr": ticket_ocr_service.capabilities(),
        "weather_api": {"reachable": weather_service.last_reachable},
        "counts": {
            "stations": len(station_service.by_code),
            "timetable_trains": len(train_repo.timetable),
            "history_trains": len(train_repo.history_stats),
            "geometry_segments": len(gps_service.segments),
        },
        "db": journey_repo.counts(),
        "version": settings.model_version,
    }
