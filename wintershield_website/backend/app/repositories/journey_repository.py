"""SQLite repository for journey assessments, prediction logs, and replay sessions."""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import func

from app.database import AppMeta, JourneyRecord, PredictionRecord, ReplaySession, SessionLocal


class JourneyRepository:
    def save_journey(
        self,
        journey_id: str,
        mode: str,
        request_data: dict[str, Any],
        risk: str,
        margin_min: Optional[float],
        assessment: dict[str, Any],
    ) -> None:
        with SessionLocal() as db:
            rec = JourneyRecord(
                id=journey_id,
                mode=mode,
                request=request_data,
                risk=risk,
                margin_min=margin_min,
                assessment=assessment,
            )
            db.merge(rec)
            # Log individual stop predictions for traceability
            for key in ("train_a", "train_b"):
                tf = assessment.get(key)
                if not tf:
                    continue
                tn = tf.get("train_number", "")
                for st in tf.get("stops", []):
                    if st.get("predicted_delay_min") is not None and st.get("in_journey"):
                        db.add(
                            PredictionRecord(
                                journey_id=journey_id,
                                train_number=tn,
                                station_code=st.get("code", ""),
                                predicted_delay_min=float(st["predicted_delay_min"]),
                                p90_delay_min=float(st.get("p90_delay_min") or st["predicted_delay_min"]),
                            )
                        )
            db.commit()

    def list_history(self, limit: int = 25) -> list[dict[str, Any]]:
        with SessionLocal() as db:
            rows = (
                db.query(JourneyRecord)
                .order_by(JourneyRecord.created_at.desc())
                .limit(limit)
                .all()
            )
            return [
                {
                    "journey_id": r.id,
                    "created_at": r.created_at.isoformat() + "Z" if r.created_at else None,
                    "request": r.request,
                    "risk": r.risk,
                    "margin_min": r.margin_min,
                    "mode": r.mode,
                }
                for r in rows
            ]

    def save_replay_session(self, session_id: str, scenario_id: str, state: dict[str, Any]) -> None:
        with SessionLocal() as db:
            db.merge(ReplaySession(id=session_id, scenario_id=scenario_id, state=state))
            db.commit()

    def get_replay_session(self, session_id: str) -> Optional[dict[str, Any]]:
        with SessionLocal() as db:
            r = db.get(ReplaySession, session_id)
            if not r:
                return None
            return {"id": r.id, "scenario_id": r.scenario_id, "state": dict(r.state or {})}

    def counts(self) -> dict[str, int]:
        with SessionLocal() as db:
            return {
                "journeys": int(db.query(func.count(JourneyRecord.id)).scalar() or 0),
                "replay_sessions": int(db.query(func.count(ReplaySession.id)).scalar() or 0),
            }

    def set_meta(self, key: str, value: str) -> None:
        with SessionLocal() as db:
            db.merge(AppMeta(key=key, value=value))
            db.commit()


journey_repo = JourneyRepository()
