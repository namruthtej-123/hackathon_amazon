"""SQLite persistence (journey history, replay sessions, predictions, metadata)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Column, DateTime, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings

engine = create_engine(f"sqlite:///{settings.db_path.as_posix()}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base = declarative_base()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class JourneyRecord(Base):
    __tablename__ = "journeys"
    id = Column(String, primary_key=True)
    created_at = Column(DateTime, default=_utcnow, index=True)
    mode = Column(String, default="LIVE")
    request = Column(JSON)
    risk = Column(String, index=True)
    margin_min = Column(Float, nullable=True)
    assessment = Column(JSON)


class PredictionRecord(Base):
    __tablename__ = "predictions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    journey_id = Column(String, index=True)
    train_number = Column(String, index=True)
    station_code = Column(String)
    predicted_delay_min = Column(Float)
    p90_delay_min = Column(Float)
    created_at = Column(DateTime, default=_utcnow)


class ReplaySession(Base):
    __tablename__ = "replay_sessions"
    id = Column(String, primary_key=True)
    scenario_id = Column(String)
    created_at = Column(DateTime, default=_utcnow)
    state = Column(JSON)  # {"idx_a": int, "idx_b": int, "step": int, "last": {...}}


class AppMeta(Base):
    __tablename__ = "app_meta"
    key = Column(String, primary_key=True)
    value = Column(Text)


def init_db() -> None:
    Base.metadata.create_all(engine)
