from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.services.metrics_service import metrics_service
from app.services.ml_service import ml_service

router = APIRouter(prefix="/api/models", tags=["Model Intelligence"])


@router.get("/metrics")
def model_metrics():
    return metrics_service.get_metrics()


@router.get("/health")
def model_health():
    return ml_service.health()


@router.get("/artifacts/{name}")
def model_artifact(name: str):
    p = metrics_service.get_artifact_path(name)
    if not p:
        raise HTTPException(status_code=404, detail=f"Model evaluation artifact '{name}' not found.")
    return FileResponse(p, media_type="image/png")
