"""Automated backend tests for WinterShield AI (services, math, ML, OCR, REST APIs, edge cases)."""
from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import patch

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.connection_service import connection_service
from app.services.ml_service import ml_service
from app.services.ticket_parser import ticket_parser
from app.services.weather_service import calc_fog_risk, weather_service
from app.utils.datetime_utils import IST


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


# ----------------------------------------------------------------- 1. Health & System
def test_health_and_system(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    d = r.json()
    assert d["models_loaded"] is True
    assert d["datasets"]["stations"] is True
    assert d["datasets"]["timetable"] is True

    rs = client.get("/api/system/status")
    assert rs.status_code == 200
    sd = rs.json()
    assert sd["live_railway_feed"] is False
    assert sd["counts"]["stations"] > 5000
    assert sd["counts"]["timetable_trains"] > 3000


# ----------------------------------------------------------------- 2. Stations & Trains
def test_station_lookup(client):
    r = client.get("/api/stations?q=NDLS")
    assert r.status_code == 200
    rows = r.json()
    assert len(rows) >= 1
    assert rows[0]["code"] == "NDLS"
    assert 28.0 < rows[0]["lat"] < 29.0

    r_empty = client.get("/api/stations?q=ZZZZZZ")
    assert r_empty.status_code == 200
    assert r_empty.json() == []


def test_train_lookup_route_and_status(client):
    r = client.get("/api/trains/12723")
    assert r.status_code == 200
    d = r.json()
    assert d["train_number"] == "12723"
    assert d["source"] == "TIMETABLE/DATASET ESTIMATE ONLY"

    rr = client.get("/api/trains/12723/route")
    assert rr.status_code == 200
    assert len(rr.json()["stops"]) >= 5

    rst = client.get("/api/trains/12723/status")
    assert rst.status_code == 200
    assert rst.json()["live_available"] is False
    assert rst.json()["provenance"] == "TIMETABLE/DATASET ESTIMATE ONLY"

    r404 = client.get("/api/trains/99999")
    assert r404.status_code == 404


# ----------------------------------------------------------------- 3. ML Models & Feature Order
def test_model_health_and_metrics(client):
    rh = client.get("/api/models/health")
    assert rh.status_code == 200
    hd = rh.json()
    assert hd["status"] == "loaded"
    assert hd["feature_count"] == 34
    assert all(hd["models"].values())

    rm = client.get("/api/models/metrics")
    assert rm.status_code == 200
    md = rm.json()
    assert len(md["metrics"]) >= 4
    assert "shap_bar" in md["artifacts"]


def test_predict_station_and_unavailable_model(client):
    payload = {
        "train_number": "12723",
        "from_station": "HYB",
        "to_station": "SC",
        "departure_time": "2026-12-20T06:00:00+05:30",
        "scheduled_run_min": 20,
        "current_delay_min": 10,
        "seq": 2,
    }
    with patch.object(weather_service, "get_points_weather", return_value=[{"lat": 17.43, "lon": 78.50, "fog_risk": "UNKNOWN", "source": "UNAVAILABLE"}]):
        r = client.post("/api/predict/station", json=payload)
    assert r.status_code == 200
    d = r.json()
    assert d["degraded"] is True
    assert set(d["model_breakdown"].keys()) == {"lightgbm", "xgboost", "causal_gru", "ensemble", "p90"}

    # Unavailable model -> explicit 503 (never fabricate predictions)
    orig = ml_service.loaded
    try:
        ml_service.loaded = False
        r503 = client.post("/api/predict/station", json=payload)
        assert r503.status_code == 503
    finally:
        ml_service.loaded = orig


def test_xgboost_produces_valid_nonzero_predictions(client):
    """Verify XGBoost produces finite, non-zero predictions that respond to delay & fog inputs."""
    cases = [
        {"current_delay_min": 15, "prev_1_delay_min": 12, "scheduled_run_min": 40, "fog": "LOW"},
        {"current_delay_min": 45, "prev_1_delay_min": 38, "scheduled_run_min": 65, "fog": "HIGH"},
        {"current_delay_min": 90, "prev_1_delay_min": 80, "scheduled_run_min": 90, "fog": "HIGH"},
    ]
    xgb_preds = []
    for c in cases:
        wx = [{
            "lat": 26.45, "lon": 80.35, "temperature": 9.0, "humidity": 96.0 if c["fog"] == "HIGH" else 55.0,
            "dew_point": 8.5 if c["fog"] == "HIGH" else 2.0, "pressure": 1014.0, "wind_speed": 2.0,
            "visibility_m": 150.0 if c["fog"] == "HIGH" else 8000.0, "precipitation": 0.0,
            "weather_code": 45 if c["fog"] == "HIGH" else 0, "dew_depression": 0.5 if c["fog"] == "HIGH" else 7.0,
            "fog_risk": c["fog"], "source": "OPEN-METEO FORECAST",
        }]
        payload = {
            "train_number": "12723",
            "from_station": "HYB",
            "to_station": "SC",
            "departure_time": "2026-12-20T06:00:00+05:30",
            "scheduled_run_min": c["scheduled_run_min"],
            "current_delay_min": c["current_delay_min"],
            "prev_1_delay_min": c["prev_1_delay_min"],
            "seq": 4,
        }
        with patch.object(weather_service, "get_points_weather", return_value=wx):
            r = client.post("/api/predict/station", json=payload)
        assert r.status_code == 200
        bd = r.json()["model_breakdown"]
        assert bd["xgboost"] != 0.0
        assert bd["lightgbm"] != 0.0
        xgb_preds.append(bd["xgboost"])
    # Higher input delay must produce higher XGBoost predicted delay
    assert xgb_preds[2] > xgb_preds[0]


# ----------------------------------------------------------------- 4. Connection Risk Edge Cases
def test_connection_math_edge_cases():
    t0 = datetime(2026, 12, 20, 10, 0, tzinfo=IST)

    # Normal safe buffer (60 min gap, 15 min transfer -> +45 min margin)
    safe = connection_service.evaluate(
        pred_arr_a=t0, pred_dep_b=t0 + timedelta(minutes=60),
        sched_arr_a=t0, sched_dep_b=t0 + timedelta(minutes=60),
        sigma_a=5.0, sigma_b=5.0, transfer_min=15, inputs_provenance={},
    )
    assert safe["risk"] == "SAFE"
    assert safe["margin_min"] == 45.0

    # Only Train A delayed -> MISSED
    missed = connection_service.evaluate(
        pred_arr_a=t0 + timedelta(minutes=45), pred_dep_b=t0 + timedelta(minutes=40),
        sched_arr_a=t0, sched_dep_b=t0 + timedelta(minutes=40),
        sigma_a=6.0, sigma_b=4.0, transfer_min=15, inputs_provenance={},
    )
    assert missed["risk"] == "MISSED"
    assert missed["margin_min"] == -20.0

    # Both trains delayed equally -> still SAFE
    both = connection_service.evaluate(
        pred_arr_a=t0 + timedelta(minutes=30), pred_dep_b=t0 + timedelta(minutes=90),
        sched_arr_a=t0, sched_dep_b=t0 + timedelta(minutes=60),
        sigma_a=5.0, sigma_b=5.0, transfer_min=15, inputs_provenance={},
    )
    assert both["risk"] == "SAFE"
    assert both["margin_min"] == 45.0

    # Only Train B delayed -> extra margin
    b_only = connection_service.evaluate(
        pred_arr_a=t0, pred_dep_b=t0 + timedelta(minutes=75),
        sched_arr_a=t0, sched_dep_b=t0 + timedelta(minutes=40),
        sigma_a=5.0, sigma_b=5.0, transfer_min=15, inputs_provenance={},
    )
    assert b_only["risk"] == "SAFE"
    assert b_only["margin_min"] == 60.0

    # Insufficient transfer time -> HIGH_RISK / MISSED
    short_xfer = connection_service.evaluate(
        pred_arr_a=t0, pred_dep_b=t0 + timedelta(minutes=20),
        sched_arr_a=t0, sched_dep_b=t0 + timedelta(minutes=20),
        sigma_a=5.0, sigma_b=5.0, transfer_min=30, inputs_provenance={},
    )
    assert short_xfer["risk"] == "MISSED"

    # Missing arrival -> UNKNOWN
    unk = connection_service.evaluate(
        pred_arr_a=None, pred_dep_b=t0, sched_arr_a=None, sched_dep_b=t0,
        sigma_a=None, sigma_b=None, transfer_min=15, inputs_provenance={},
    )
    assert unk["risk"] == "UNKNOWN"


# ----------------------------------------------------------------- 5. Weather Fallback & Fog Rules
def test_fog_risk_rules_and_weather_fallback(client):
    assert calc_fog_risk(96.0, 8.0, 7.5, 2.0, None, None) == "HIGH"
    assert calc_fog_risk(91.0, 10.0, 8.5, 4.0, None, None) == "MEDIUM"
    assert calc_fog_risk(50.0, 28.0, 12.0, 10.0, 10000.0, 0) == "LOW"
    assert calc_fog_risk(None, None, None, None, None, None) == "UNKNOWN"

    with patch.object(weather_service, "_fetch_batch", return_value={}):
        r = client.post("/api/weather/segment", json={"points": [{"lat": 28.64, "lon": 77.22, "time": "2099-01-01T06:00:00+05:30"}]})
    assert r.status_code == 200
    pt = r.json()["points"][0]
    assert pt["fog_risk"] == "UNKNOWN"
    assert pt["source"] == "UNAVAILABLE"


# ----------------------------------------------------------------- 6. Journey Assess & Alternatives
def test_journey_assess_single_and_alternatives(client):
    req = {
        "train_a": "12723",
        "train_b": None,
        "boarding": "HYB",
        "interchange": None,
        "destination": "KZJ",
        "journey_date": "2026-12-20",
        "transfer_min": 15,
    }
    with patch.object(weather_service, "get_points_weather", side_effect=lambda pts: [{"lat": p["lat"], "lon": p["lon"], "time": p["time"], "temperature": 12.0, "humidity": 96.0, "dew_point": 11.5, "pressure": 1012.0, "wind_speed": 2.0, "visibility_m": 150.0, "precipitation": 0.0, "weather_code": 45, "dew_depression": 0.5, "fog_risk": "HIGH", "source": "OPEN-METEO FORECAST"} for p in pts]):
        r = client.post("/api/journeys/assess", json=req)
    assert r.status_code == 200
    d = r.json()
    assert d["connection"]["single_train"] is True
    assert d["train_a"]["train_number"] == "12723"
    assert len(d["weather_points"]) >= 1

    # Alternatives for nonexistent corridor -> graceful empty list + message
    ra = client.post("/api/journeys/alternatives", json={
        "train_a": "12723", "train_b": "12724", "boarding": "HYB",
        "interchange": "ZZZZ", "destination": "YYYY", "journey_date": "2026-12-20", "transfer_min": 15,
    })
    assert ra.status_code == 200
    assert ra.json()["alternatives"] == []
    assert ra.json()["message"] is not None


# ----------------------------------------------------------------- 7. Ticket Upload (PDF) & Privacy
def test_ticket_pdf_upload_and_confirm(client):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (50, 72),
        "IRCTC ELECTRONIC RESERVATION SLIP\n"
        "PNR No: 452-819-3047\n"
        "Passenger Name: John Doe  Mobile: 9876543210\n"
        "Train No: 12723 / TELANGANA SF EXP\n"
        "Date of Journey: 20-Dec-2026  Class: 3A  Quota: GN  Status: CNF\n"
        "From: HYDERABAD (HYB)   To: NEW DELHI (NDLS)\n"
        "Departure: 06:00   Arrival: 08:00\n",
    )
    pdf_bytes = doc.tobytes()
    doc.close()

    r = client.post("/api/tickets/upload", files={"files": ("irctc_ticket.pdf", pdf_bytes, "application/pdf")})
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "extraction_completed"
    assert d["extracted_data"]["pnr_masked"] == "XXXXXX3047"
    # Privacy: passenger name & phone must NOT appear anywhere in response
    raw_str = str(d)
    assert "John Doe" not in raw_str
    assert "9876543210" not in raw_str
    assert d["proposed_journey"]["train_a"] == "12723"
    assert d["proposed_journey"]["boarding"] == "HYB"
    assert d["proposed_journey"]["destination"] == "NDLS"
    assert d["proposed_journey"]["journey_date"] == "2026-12-20"
    assert d["requires_confirmation"] is True

    # Confirm valid journey
    rc = client.post("/api/tickets/confirm", json={
        "ticket_id": d["ticket_id"],
        "train_a": "12723",
        "boarding": "HYB",
        "destination": "NDLS",
        "journey_date": "2026-12-20",
        "transfer_min": 15,
    })
    assert rc.status_code == 200
    assert rc.json()["valid"] is True

    # Reject empty/invalid file
    r_bad = client.post("/api/tickets/upload", files={"files": ("bad.txt", b"hello", "text/plain")})
    assert r_bad.status_code == 422


# ----------------------------------------------------------------- 8. Replay & Re-Anchoring
def test_replay_start_and_step(client):
    rs = client.get("/api/trains/samples")
    assert rs.status_code == 200
    scenarios = rs.json()["scenarios"]
    assert len(scenarios) >= 1
    sid = scenarios[0]["id"]

    mock_wx = lambda pts: [
        {
            "lat": p["lat"], "lon": p["lon"], "time": p["time"],
            "temperature": 14.0, "humidity": 88.0, "dew_point": 12.0,
            "pressure": 1013.0, "wind_speed": 4.0, "visibility_m": 1200.0,
            "precipitation": 0.0, "weather_code": 3, "dew_depression": 2.0,
            "fog_risk": "LOW", "source": "OPEN-METEO HISTORICAL",
        }
        for p in pts
    ]
    with patch.object(weather_service, "get_points_weather", side_effect=mock_wx):
        r0 = client.post("/api/replay/start", json={"scenario_id": sid})
        assert r0.status_code == 200
        d0 = r0.json()
        assert d0["step"] == 0
        assert d0["assessment"]["mode"] == "REPLAY"

        r1 = client.post("/api/replay/step", json={"session_id": d0["session_id"], "train": "A"})
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["step"] == 1
        assert d1["what_changed"] is not None
        assert len(d1["what_changed"]["messages"]) >= 1


# ----------------------------------------------------------------- 9. Automatic Journey Discovery, Availability & Coverage
def test_journey_discovery_direct_and_connecting(client):
    # Direct train test (HYB -> NDLS has Telangana Express 12723 etc.)
    r_dir = client.post("/api/journeys/discover", json={
        "source": "HYB",
        "destination": "NDLS",
        "journey_date": "2026-12-20",
        "transfer_min": 15,
    })
    assert r_dir.status_code == 200
    dd = r_dir.json()
    assert dd["source"]["code"] == "HYB"
    assert dd["destination"]["code"] == "NDLS"
    assert len(dd["direct_trains"]) >= 1
    assert dd["direct_trains"][0]["legs"][0]["availability"]["message"] == "Live seat availability unavailable"

    # Connecting journey test (HYB -> LKO discovers multi-hub connecting itineraries)
    r_conn = client.post("/api/journeys/discover", json={
        "source": "HYB",
        "destination": "LKO",
        "journey_date": "2026-12-20",
        "transfer_min": 15,
    })
    assert r_conn.status_code == 200
    dc = r_conn.json()
    assert len(dc["connecting_journeys"]) >= 1
    first = dc["connecting_journeys"][0]
    assert len(first["legs"]) == 2
    assert first["interchange"] is not None
    assert first["transfer_buffer_min"] is not None
    assert first["assess_request"]["train_a"] == first["legs"][0]["train_number"]
    assert first["assess_request"]["train_b"] == first["legs"][1]["train_number"]

    # Coverage endpoint
    rcov = client.get("/api/system/coverage")
    assert rcov.status_code == 200
    cov = rcov.json()
    assert cov["total_timetable_trains"] >= 4094
    assert cov["total_geocoded_stations"] >= 8000
    assert cov["live_seat_availability"] is False

