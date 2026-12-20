from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, HTTPException

from app.schemas import StationPredictRequest, StopPrediction
from app.services.ml_service import ml_service
from app.services.railway_service import railway_service
from app.services.station_service import station_service
from app.services.weather_service import weather_service
from app.utils.datetime_utils import iso, parse_iso
from app.utils.validators import norm_station, norm_train

router = APIRouter(prefix="/api/predict", tags=["Predictions"])


@router.post("/station", response_model=StopPrediction)
def predict_station(req: StationPredictRequest):
    if not ml_service.loaded:
        raise HTTPException(status_code=503, detail="WinterShield ML models are currently unavailable.")
    tn = norm_train(req.train_number) or req.train_number
    s_from = norm_station(req.from_station) or req.from_station
    s_to = norm_station(req.to_station) or req.to_station

    try:
        dep_dt = parse_iso(req.departure_time)
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid ISO-8601 departure_time.")

    info = railway_service.get_train(tn)
    cat = req.category or (info["category"] if info else "MEX")

    arr_est = dep_dt + timedelta(minutes=req.scheduled_run_min)
    coords_to = station_service.coords(s_to)
    wx_pt = None
    wx_agg = {"available": False, "fog_risk": "UNKNOWN", "source": "UNAVAILABLE"}
    if coords_to:
        pts = weather_service.get_points_weather([{"lat": coords_to[0], "lon": coords_to[1], "time": iso(arr_est)}])
        if pts:
            wx_pt = pts[0]
            wx_agg = weather_service.aggregate_segment_weather(pts)

    fvec, degraded, notes = ml_service.build_feature_vector(
        train_number=tn,
        category=cat,
        station_code=s_from,
        next_station=s_to,
        seq=req.seq,
        dep_dt_ist=dep_dt,
        scheduled_run_min=req.scheduled_run_min,
        current_delay_min=req.current_delay_min,
        prev_1_delay_min=req.prev_1_delay_min,
        prev_2_delay_min=req.prev_2_delay_min,
        wx_agg=wx_agg,
        cum_prev_fog_exposure_min=0.0,
    )
    pred = ml_service.predict_step(fvec, [])
    pred_arr = iso(dep_dt + timedelta(minutes=req.scheduled_run_min + pred["predicted_delay_min"] - req.current_delay_min))
    return StopPrediction(
        predicted_delay_min=pred["predicted_delay_min"],
        p90_delay_min=pred["p90_delay_min"],
        sigma_min=pred["sigma_min"],
        predicted_arrival=pred_arr,
        model_breakdown=pred["model_breakdown"],
        weather=wx_pt,
        model=pred["model"],
        predicted_at=pred["predicted_at"],
        degraded=degraded,
        notes=notes,
    )
