"""Pydantic request/response schemas (see docs/API_CONTRACT.md)."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.validators import norm_station, norm_train

Risk = Literal["SAFE", "TIGHT", "HIGH_RISK", "MISSED", "UNKNOWN"]


class Flexible(BaseModel):
    model_config = ConfigDict(extra="allow")


# ---------------------------------------------------------------- requests
class JourneyRequest(BaseModel):
    train_a: str = Field(..., examples=["12723"])
    train_b: Optional[str] = Field(None, examples=["12627"])
    boarding: str = Field(..., examples=["HYB"])
    interchange: Optional[str] = None
    destination: str
    journey_date: str = Field(..., examples=["2026-12-20"], pattern=r"^\d{4}-\d{2}-\d{2}$")
    transfer_min: int = Field(15, ge=0, le=360)

    @field_validator("train_a", "train_b")
    @classmethod
    def _t(cls, v):
        v = norm_train(v) if v else None
        return v or None

    @field_validator("boarding", "interchange", "destination")
    @classmethod
    def _s(cls, v):
        return norm_station(v) or None


class WeatherPointIn(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    time: str


class WeatherSegmentRequest(BaseModel):
    points: list[WeatherPointIn] = Field(..., min_length=1, max_length=500)


class StationPredictRequest(BaseModel):
    train_number: str
    from_station: str
    to_station: str
    departure_time: str
    scheduled_run_min: float = Field(..., gt=0, le=2000)
    current_delay_min: float
    prev_1_delay_min: float = 0.0
    prev_2_delay_min: float = 0.0
    seq: int = Field(1, ge=1)
    category: Optional[str] = None


class ReplayStartRequest(BaseModel):
    scenario_id: str


class ReplayStepRequest(BaseModel):
    session_id: str
    train: Literal["A", "B"] = "A"


class AlternativesRequest(JourneyRequest):
    earliest_departure: Optional[str] = None


class DiscoverJourneyRequest(BaseModel):
    source: str = Field(..., min_length=2, examples=["HYB"])
    destination: str = Field(..., min_length=2, examples=["LKO"])
    journey_date: str = Field(..., examples=["2026-12-20"], pattern=r"^\d{4}-\d{2}-\d{2}$")
    preferred_departure: Optional[str] = Field(None, examples=["06:00"])
    transfer_min: int = Field(15, ge=0, le=240)
    max_wait_min: int = Field(480, ge=15, le=1440)
    limit: int = Field(8, ge=1, le=20)


class TicketConfirmRequest(BaseModel):
    ticket_id: str
    train_a: Optional[str] = None
    train_b: Optional[str] = None
    boarding: Optional[str] = None
    interchange: Optional[str] = None
    destination: Optional[str] = None
    journey_date: Optional[str] = None
    transfer_min: int = Field(15, ge=0, le=360)


# ---------------------------------------------------------------- responses
class Station(BaseModel):
    code: str
    name: str
    state: Optional[str] = None
    zone: Optional[str] = None
    lat: float
    lon: float


class WeatherPoint(Flexible):
    lat: float
    lon: float
    time: Optional[str] = None
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    dew_point: Optional[float] = None
    pressure: Optional[float] = None
    wind_speed: Optional[float] = None
    visibility_m: Optional[float] = None
    precipitation: Optional[float] = None
    weather_code: Optional[int] = None
    dew_depression: Optional[float] = None
    fog_risk: str = "UNKNOWN"
    source: str = "UNAVAILABLE"


class WeatherSegmentResponse(BaseModel):
    points: list[WeatherPoint]
    attribution: str = "Weather data by Open-Meteo.com (CC BY 4.0)"


class StopPrediction(Flexible):
    predicted_delay_min: float
    p90_delay_min: float
    sigma_min: float
    predicted_arrival: Optional[str]
    model_breakdown: dict[str, float]
    weather: Optional[WeatherPoint]
    model: dict[str, str]
    predicted_at: str
    degraded: bool
    notes: list[str] = []


class Connection(Flexible):
    risk: Risk
    margin_min: Optional[float]
    scheduled_margin_min: Optional[float]
    transfer_min: int
    sigma_a_min: Optional[float]
    sigma_b_min: Optional[float]
    combined_sigma_min: Optional[float]
    miss_probability: Optional[float]
    predicted_arrival_a: Optional[str]
    predicted_departure_b: Optional[str]
    scheduled_arrival_a: Optional[str]
    scheduled_departure_b: Optional[str]
    formula: str
    thresholds: dict[str, float]
    inputs: dict[str, Any]
    single_train: bool


class JourneyAssessment(Flexible):
    journey_id: str
    created_at: str
    mode: str
    request: dict[str, Any]
    train_a: dict[str, Any]
    train_b: Optional[dict[str, Any]]
    connection: Connection
    weather_summary: dict[str, Any]
    weather_points: list[dict[str, Any]]
    explanation: list[str]
    warnings: list[str]
    model: dict[str, Any]


class ReplayResponse(BaseModel):
    session_id: str
    step: int
    scenario: dict[str, Any]
    assessment: JourneyAssessment
    what_changed: Optional[dict[str, Any]]
    finished: dict[str, bool]


class AlternativesResponse(BaseModel):
    alternatives: list[dict[str, Any]]
    criteria: list[str]
    message: Optional[str] = None


class TicketExtraction(Flexible):
    ticket_id: str
    status: str
    document_type: str
    pages: int
    ocr_engine: str
    extracted_data: dict[str, Any]
    proposed_journey: dict[str, Any]
    confidence: dict[str, float]
    field_status: dict[str, str]
    missing_fields: list[str]
    warnings: list[str]
    requires_confirmation: bool = True


class TicketConfirmResponse(BaseModel):
    valid: bool
    errors: list[str]
    warnings: list[str]
    journey_request: Optional[dict[str, Any]]
