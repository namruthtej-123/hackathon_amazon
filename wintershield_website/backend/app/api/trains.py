from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.services.railway_service import railway_service

router = APIRouter(prefix="/api/trains", tags=["Trains"])


@router.get("/samples")
def get_samples():
    return railway_service.get_samples()


@router.get("/{train_number}")
def get_train(train_number: str):
    data = railway_service.get_train(train_number)
    if not data:
        raise HTTPException(status_code=404, detail=f"Train '{train_number}' not found in verified timetable dataset.")
    return data


@router.get("/{train_number}/route")
def get_train_route(train_number: str):
    data = railway_service.get_route(train_number, include_geometry=True)
    if not data:
        raise HTTPException(status_code=404, detail=f"Route for train '{train_number}' not found.")
    return data


@router.get("/{train_number}/status")
def get_train_status(train_number: str):
    data = railway_service.get_status(train_number)
    if not data:
        raise HTTPException(status_code=404, detail=f"Train '{train_number}' not found.")
    return data
