"""Deterministic passenger connection-risk mathematics.
Connection Margin = Predicted Departure(B) - Predicted Arrival(A) - Required Transfer Time
Combined Uncertainty = sqrt(sigma_A^2 + sigma_B^2)
Miss Probability = Phi(-margin / combined_sigma)
"""
from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Optional

from app.config import settings
from app.utils.calculations import norm_cdf
from app.utils.datetime_utils import iso, minutes_between


class ConnectionService:
    def evaluate(
        self,
        *,
        pred_arr_a: Optional[datetime],
        pred_dep_b: Optional[datetime],
        sched_arr_a: Optional[datetime],
        sched_dep_b: Optional[datetime],
        sigma_a: Optional[float],
        sigma_b: Optional[float],
        transfer_min: int,
        inputs_provenance: dict[str, Any],
        single_train: bool = False,
    ) -> dict[str, Any]:
        thresholds = {
            "tight_prob": settings.tight_prob,
            "high_risk_prob": settings.high_risk_prob,
            "missed_prob": settings.missed_prob,
        }
        formula = "Connection Margin = Predicted Departure(B) - Predicted Arrival(A) - Required Transfer Time"
        sched_margin = (
            round(minutes_between(sched_arr_a, sched_dep_b) - transfer_min, 1)
            if (sched_arr_a and sched_dep_b)
            else None
        )
        if single_train or pred_arr_a is None or pred_dep_b is None:
            return {
                "risk": "UNKNOWN",
                "margin_min": None,
                "scheduled_margin_min": sched_margin,
                "transfer_min": transfer_min,
                "sigma_a_min": round(sigma_a, 1) if sigma_a is not None else None,
                "sigma_b_min": round(sigma_b, 1) if sigma_b is not None else None,
                "combined_sigma_min": None,
                "miss_probability": None,
                "predicted_arrival_a": iso(pred_arr_a),
                "predicted_departure_b": iso(pred_dep_b),
                "scheduled_arrival_a": iso(sched_arr_a),
                "scheduled_departure_b": iso(sched_dep_b),
                "formula": formula,
                "thresholds": thresholds,
                "inputs": inputs_provenance,
                "single_train": single_train,
            }

        margin = minutes_between(pred_arr_a, pred_dep_b) - transfer_min
        sa = max(float(sigma_a or settings.min_sigma_min), 0.1)
        sb = max(float(sigma_b or settings.min_sigma_min), 0.1)
        comb_sigma = math.hypot(sa, sb)
        miss_prob = norm_cdf(-margin / comb_sigma)

        if margin < 0 and miss_prob > settings.missed_prob:
            risk = "MISSED"
        elif miss_prob >= settings.high_risk_prob:
            risk = "HIGH_RISK"
        elif miss_prob >= settings.tight_prob:
            risk = "TIGHT"
        else:
            risk = "SAFE"

        return {
            "risk": risk,
            "margin_min": round(margin, 1),
            "scheduled_margin_min": sched_margin,
            "transfer_min": transfer_min,
            "sigma_a_min": round(sa, 1),
            "sigma_b_min": round(sb, 1),
            "combined_sigma_min": round(comb_sigma, 1),
            "miss_probability": round(miss_prob, 4),
            "predicted_arrival_a": iso(pred_arr_a),
            "predicted_departure_b": iso(pred_dep_b),
            "scheduled_arrival_a": iso(sched_arr_a),
            "scheduled_departure_b": iso(sched_dep_b),
            "formula": formula,
            "thresholds": thresholds,
            "inputs": inputs_provenance,
            "single_train": False,
        }


connection_service = ConnectionService()
