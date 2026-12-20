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


@router.get("/system/coverage")
def system_coverage():
    """Honest nationwide Indian Railways coverage report based on actually loaded data."""
    return {
        "total_timetable_trains": len(train_repo.timetable),
        "total_history_trains": len(train_repo.history_stats),
        "total_geocoded_stations": len(station_service.by_code),
        "total_timetable_stations": len(train_repo.station_trains),
        "total_geometry_segments": len(gps_service.segments),
        "sources": [
            "NTES RailPull timetable snapshots (4,094 trains)",
            "Preprocessed Indian Railways reference database (augmenting to 4,790 unique trains)",
            "DataMeet Indian Railways geocoded stations dataset (8,697+ stations)",
            "Open-Meteo Forecast & Historical APIs (CC BY 4.0)",
        ],
        "live_running_status": False,
        "live_seat_availability": False,
        "limitations": [
            f"Covers {len(train_repo.timetable):,} verified Indian Railways trains in the local derived timetable (full Indian Railways network has ~11,000+ trains including suburban/MEMU/special services).",
            "Live train running status and live IRCTC seat availability require authorized third-party or official API credentials.",
            "Historical delay statistics cover winter & spring corridor runs recorded in the training dataset.",
        ],
    }
