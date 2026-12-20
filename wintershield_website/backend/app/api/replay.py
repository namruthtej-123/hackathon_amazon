from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException

from app.repositories.journey_repository import journey_repo
from app.repositories.train_repository import train_repo
from app.schemas import ReplayResponse, ReplayStartRequest, ReplayStepRequest
from app.services.ml_service import ml_service
from app.services.prediction_engine import prediction_engine
from app.services.railway_service import railway_service

router = APIRouter(prefix="/api/replay", tags=["Replay & Re-Anchoring"])


def _load_obs_map(train_number: str, start_date_iso: str) -> dict[str, dict[str, Any]]:
    rows = train_repo.get_historical_run(train_number, start_date_iso)
    return {r["code"]: r for r in rows}


def _stop_bounds(train_number: str, board_code: str, alight_code: str) -> tuple[int, int]:
    rt = railway_service.get_route(train_number, include_geometry=False)
    if not rt:
        return 0, 0
    codes = [s["code"] for s in rt["stops"]]
    b = codes.index(board_code) if board_code in codes else 0
    a = codes.index(alight_code) if alight_code in codes else len(codes) - 1
    return b, a


@router.post("/start", response_model=ReplayResponse)
def replay_start(req: ReplayStartRequest):
    if not ml_service.loaded:
        raise HTTPException(status_code=503, detail="WinterShield ML models are currently unavailable.")
    sc = railway_service.get_scenario(req.scenario_id)
    if not sc:
        raise HTTPException(status_code=404, detail=f"Replay scenario '{req.scenario_id}' not found.")

    jreq = sc["request"]
    b_a, end_a = _stop_bounds(jreq["train_a"], jreq["boarding"], jreq["interchange"])
    b_b, end_b = _stop_bounds(jreq["train_b"], jreq["interchange"], jreq["destination"])
    # Start Train A at boarding stop, Train B two stops before interchange (or origin)
    start_b = max(0, b_b - 2)

    obs_a = _load_obs_map(jreq["train_a"], sc["start_date_a"])
    obs_b = _load_obs_map(jreq["train_b"], sc["start_date_b"])

    assessment = prediction_engine.assess_journey(
        jreq,
        mode="REPLAY",
        start_date_a=date.fromisoformat(sc["start_date_a"]),
        start_date_b=date.fromisoformat(sc["start_date_b"]),
        obs_a=obs_a,
        obs_b=obs_b,
        anchor_a=b_a,
        anchor_b=start_b,
        persist=True,
    )
    session_id = str(uuid.uuid4())
    state = {
        "idx_a": b_a,
        "end_a": end_a,
        "idx_b": start_b,
        "end_b": end_b,
        "step": 0,
        "last_margin": assessment["connection"]["margin_min"],
        "last_risk": assessment["connection"]["risk"],
    }
    journey_repo.save_replay_session(session_id, sc["id"], state)
    return ReplayResponse(
        session_id=session_id,
        step=0,
        scenario={"id": sc["id"], "name": sc["name"], "historical_date": sc["historical_date"]},
        assessment=assessment,
        what_changed=None,
        finished={"A": b_a >= end_a, "B": start_b >= end_b},
    )


@router.post("/step", response_model=ReplayResponse)
def replay_step(req: ReplayStepRequest):
    if not ml_service.loaded:
        raise HTTPException(status_code=503, detail="WinterShield ML models are currently unavailable.")
    sess = journey_repo.get_replay_session(req.session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Replay session not found. Start a scenario first.")
    sc = railway_service.get_scenario(sess["scenario_id"])
    if not sc:
        raise HTTPException(status_code=404, detail="Replay scenario no longer exists.")

    st = sess["state"]
    prev_margin = st.get("last_margin")
    prev_risk = st.get("last_risk")

    if req.train == "A" and st["idx_a"] < st["end_a"]:
        st["idx_a"] += 1
    elif req.train == "B" and st["idx_b"] < st["end_b"]:
        st["idx_b"] += 1
    st["step"] = int(st.get("step", 0)) + 1

    jreq = sc["request"]
    obs_a = _load_obs_map(jreq["train_a"], sc["start_date_a"])
    obs_b = _load_obs_map(jreq["train_b"], sc["start_date_b"])

    assessment = prediction_engine.assess_journey(
        jreq,
        mode="REPLAY",
        start_date_a=date.fromisoformat(sc["start_date_a"]),
        start_date_b=date.fromisoformat(sc["start_date_b"]),
        obs_a=obs_a,
        obs_b=obs_b,
        anchor_a=st["idx_a"],
        anchor_b=st["idx_b"],
        persist=False,
    )

    new_margin = assessment["connection"]["margin_min"]
    new_risk = assessment["connection"]["risk"]
    st["last_margin"] = new_margin
    st["last_risk"] = new_risk
    journey_repo.save_replay_session(req.session_id, sc["id"], st)

    # Identify the station just reached
    tf = assessment["train_a"] if req.train == "A" else assessment["train_b"]
    idx_now = st["idx_a"] if req.train == "A" else st["idx_b"]
    reached = tf["stops"][idx_now] if (tf and idx_now < len(tf["stops"])) else None
    station_lbl = f"{reached['name']} ({reached['code']})" if reached else "next station"

    msgs = []
    if reached and reached.get("actual_delay_min") is not None:
        msgs.append(
            f"Train {req.train} ({tf['train_number']}) reached {station_lbl} with recorded actual delay "
            f"{reached['actual_delay_min']:+.1f} min — downstream predictions re-anchored."
        )
    else:
        msgs.append(f"Train {req.train} advanced to {station_lbl} and downstream predictions were recalculated.")

    if prev_margin is not None and new_margin is not None:
        delta = round(new_margin - prev_margin, 1)
        msgs.append(
            f"Connection margin changed from {prev_margin:+.1f} min to {new_margin:+.1f} min "
            f"({delta:+.1f} min shift); risk is now {new_risk}."
        )
    if prev_risk and new_risk and prev_risk != new_risk:
        msgs.append(f"Connection risk classification shifted: {prev_risk} → {new_risk}.")

    return ReplayResponse(
        session_id=req.session_id,
        step=st["step"],
        scenario={"id": sc["id"], "name": sc["name"], "historical_date": sc["historical_date"]},
        assessment=assessment,
        what_changed={
            "previous_margin_min": prev_margin,
            "new_margin_min": new_margin,
            "previous_risk": prev_risk,
            "new_risk": new_risk,
            "advanced_train": req.train,
            "station": station_lbl,
            "messages": msgs,
        },
        finished={"A": st["idx_a"] >= st["end_a"], "B": st["idx_b"] >= st["end_b"]},
    )
