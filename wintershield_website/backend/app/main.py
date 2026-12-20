"""WinterShield AI — FastAPI Modular Monolith entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    alternatives,
    health,
    journeys,
    metrics,
    predictions,
    replay,
    stations,
    tickets,
    trains,
    weather,
)
from app.config import settings
from app.database import init_db
from app.repositories.train_repository import train_repo
from app.services.gps_service import gps_service
from app.services.ml_service import ml_service
from app.services.station_service import station_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
log = logging.getLogger("wintershield.main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    log.info("Starting WinterShield AI backend...")
    init_db()
    train_repo.load()
    station_service.load(extra_names=train_repo.station_names)
    gps_service.load()
    ml_service.load()
    log.info("WinterShield AI startup complete (models_loaded=%s)", ml_service.loaded)
    yield


app = FastAPI(
    title="WinterShield AI API",
    description="Fog-Aware Railway Connection Protection & Intelligent Journey Assistant (AWS Winter Hacks 2026)",
    version="1.0.0",
    lifespan=lifespan,
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (
    health.router,
    stations.router,
    trains.router,
    weather.router,
    predictions.router,
    journeys.router,
    replay.router,
    alternatives.router,
    metrics.router,
    tickets.router,
):
    app.include_router(r)
