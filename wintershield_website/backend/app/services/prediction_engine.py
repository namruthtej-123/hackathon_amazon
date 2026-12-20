"""Sequential rolling-horizon prediction engine for independent Train A and Train B
with live re-anchoring on actual observations and 20-minute route weather sampling."""
from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, timedelta
from typing import Any, Optional

from app.config import settings
from app.repositories.journey_repository import journey_repo
from app.repositories.train_repository import train_repo
from app.services.connection_service import connection_service
from app.services.gps_service import gps_service
from app.services.ml_service import ml_service
from app.services.railway_service import railway_service
from app.services.station_service import station_service
from app.services.weather_service import weather_service
from app.utils.datetime_utils import IST, combine, iso, minutes_between, now_ist, parse_iso

log = logging.getLogger("wintershield.engine")


class PredictionEngine:
    def _resolve_train_start_date(
        self, stops: list[dict[str, Any]], anchor_code: str, anchor_date: date
    ) -> date:
        for s in stops:
            if s["code"] == anchor_code:
                return anchor_date - timedelta(days=max(int(s.get("day") or 1), 1) - 1)
        return anchor_date

    def _find_stop_idx(self, stops: list[dict[str, Any]], code: str) -> Optional[int]:
        c = code.upper()
        for i, s in enumerate(stops):
            if s["code"] == c:
                return i
        return None

    def forecast_train(
        self,
        *,
        role: str,
        train_number: str,
        start_date: date,
        board_code: str,
        alight_code: str,
        actual_observations: Optional[dict[str, dict[str, Any]]] = None,
        anchor_stop_idx: Optional[int] = None,
        mode: str = "LIVE",
    ) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
        """Run independent sequential delay propagation along a single train's route.

        If `actual_observations` (keyed by station_code) and `anchor_stop_idx` are given
        (e.g. Replay mode), stops up to `anchor_stop_idx` use the recorded ACTUAL delays,
        and every downstream stop is freshly predicted from that re-anchored state.
        """
        warnings: list[str] = []
        info = railway_service.get_train(train_number)
        route = railway_service.get_route(train_number, include_geometry=True)
        if not info or not route:
            raise ValueError(f"Train {train_number} not found in verified timetable dataset.")

        stops = route["stops"]
        b_idx = self._find_stop_idx(stops, board_code)
        a_idx = self._find_stop_idx(stops, alight_code)
        if b_idx is None:
            raise ValueError(f"Station {board_code} is not on train {train_number}'s timetable.")
        if a_idx is None:
            raise ValueError(f"Station {alight_code} is not on train {train_number}'s timetable.")
        if a_idx <= b_idx:
            raise ValueError(
                f"Station {alight_code} (seq {a_idx + 1}) does not follow {board_code} (seq {b_idx + 1}) on train {train_number}."
            )

        # Build scheduled IST timestamps for every stop
        sched_arrs: list[Optional[datetime]] = []
        sched_deps: list[Optional[datetime]] = []
        for s in stops:
            sa = combine(start_date, s["day"], s["sched_arr"])
            sd = combine(start_date, s["day"], s["sched_dep"])
            sched_arrs.append(sa)
            sched_deps.append(sd)

        # We simulate from max(0, b_idx - 2) up to a_idx so the GRU has short prior context
        sim_start = 0 if anchor_stop_idx is not None else max(0, b_idx - 2)
        sim_end = a_idx

        # Pre-sample 20-minute GPS-ESTIMATED coordinates and batch-fetch weather for sim_start..sim_end
        seg_samples: dict[int, tuple[str, list[dict[str, Any]]]] = {}
        wx_query_pts: list[dict[str, Any]] = []
        wx_pt_index: list[tuple[int, int, str, float, datetime]] = []

        for i in range(sim_start, sim_end):
            s_from, s_to = stops[i], stops[i + 1]
            dep_dt = sched_deps[i] or sched_arrs[i]
            arr_dt = sched_arrs[i + 1] or sched_deps[i + 1]
            if not dep_dt or not arr_dt:
                continue
            run_min = max(minutes_between(dep_dt, arr_dt), 5.0)
            method, pts = gps_service.sample_segment_points(
                s_from["code"], s_to["code"], run_min, settings.weather_interval_min
            )
            seg_samples[i] = (method, pts)
            for j, pt in enumerate(pts):
                eta = dep_dt + timedelta(minutes=pt["elapsed_min"])
                wx_query_pts.append({"lat": pt["lat"], "lon": pt["lon"], "time": iso(eta)})
                wx_pt_index.append((i, j, f"{s_from['code']}->{s_to['code']}", pt["elapsed_min"], eta))

        wx_results = weather_service.get_points_weather(wx_query_pts) if wx_query_pts else []
        seg_wx_pts: dict[int, list[dict[str, Any]]] = {}
        all_wx_points: list[dict[str, Any]] = []
        for idx_flat, (seg_i, _pt_j, seg_lbl, el_min, eta) in enumerate(wx_pt_index):
            wp = dict(wx_results[idx_flat])
            method = seg_samples[seg_i][0]
            wp["train"] = role
            wp["segment"] = seg_lbl
            wp["elapsed_min"] = el_min
            wp["eta"] = iso(eta)
            wp["gps_method"] = method
            wp["provenance"] = "GPS-ESTIMATED"
            seg_wx_pts.setdefault(seg_i, []).append(wp)
            # Include in map/analytics points if inside passenger's journey
            if b_idx <= seg_i < a_idx:
                all_wx_points.append(wp)

        # Determine initial delay at sim_start
        obs_map = actual_observations or {}
        meta = train_repo.get_meta(train_number) or {}
        hist_origin = (meta.get("origin_dep_delay") or {}).get("median")
        cur_delay = 0.0
        if stops[sim_start]["code"] in obs_map and (anchor_stop_idx is not None and sim_start <= anchor_stop_idx):
            o = obs_map[stops[sim_start]["code"]]
            if o.get("departure_delay_min") is not None:
                cur_delay = float(o["departure_delay_min"])
            elif o.get("arrival_delay_min") is not None:
                cur_delay = float(o["arrival_delay_min"])
        elif sim_start == 0 and hist_origin is not None:
            cur_delay = float(hist_origin)

        p1_delay = cur_delay
        p2_delay = cur_delay
        cum_fog = 0.0
        gru_hist: list[Any] = []
        stop_forecasts: list[dict[str, Any]] = []
        prov_pred = "REPLAY / SIMULATED" if mode == "REPLAY" else "MODEL PREDICTION"
        last_sigma = settings.min_sigma_min

        for i, s in enumerate(stops):
            sa = sched_arrs[i]
            sd = sched_deps[i]
            in_j = b_idx <= i <= a_idx
            base_stop: dict[str, Any] = {
                "seq": s["seq"],
                "code": s["code"],
                "name": s["name"],
                "lat": s["lat"],
                "lon": s["lon"],
                "in_journey": in_j,
                "day": s["day"],
                "scheduled_arrival": iso(sa),
                "scheduled_departure": iso(sd),
                "predicted_arrival": None,
                "predicted_departure": None,
                "predicted_delay_min": None,
                "p90_delay_min": None,
                "sigma_min": None,
                "actual_arrival": None,
                "actual_delay_min": None,
                "status": "ORIGIN" if i == 0 else "UNAVAILABLE",
                "provenance": "TIMETABLE/DATASET ESTIMATE ONLY",
                "weather": None,
                "fog_risk": "UNKNOWN",
                "model_breakdown": None,
            }

            if i < sim_start or i > sim_end:
                stop_forecasts.append(base_stop)
                continue

            if i == sim_start:
                is_act = anchor_stop_idx is not None and i <= anchor_stop_idx and s["code"] in obs_map
                o = obs_map.get(s["code"], {}) if is_act else {}
                base_stop["predicted_delay_min"] = round(cur_delay, 1)
                base_stop["p90_delay_min"] = round(cur_delay + settings.min_sigma_min, 1)
                base_stop["sigma_min"] = round(settings.min_sigma_min, 1)
                base_stop["predicted_arrival"] = iso(sa + timedelta(minutes=cur_delay)) if sa else None
                base_stop["predicted_departure"] = iso(sd + timedelta(minutes=cur_delay)) if sd else None
                if is_act:
                    base_stop["actual_arrival"] = o.get("actual_arrival") or base_stop["predicted_arrival"]
                    base_stop["actual_delay_min"] = round(cur_delay, 1)
                    base_stop["status"] = "ACTUAL"
                    base_stop["provenance"] = "REPLAY / SIMULATED"
                else:
                    base_stop["status"] = "ORIGIN" if i == 0 else "PREDICTED"
                    base_stop["provenance"] = prov_pred
                stop_forecasts.append(base_stop)
                continue

            # Segment (i-1 -> i)
            prev_s = stops[i - 1]
            dep_dt = sched_deps[i - 1] or sched_arrs[i - 1]
            arr_dt = sa or sd
            run_min = max(minutes_between(dep_dt, arr_dt), 5.0) if (dep_dt and arr_dt) else 30.0
            pts_wx = seg_wx_pts.get(i - 1, [])
            wx_agg = weather_service.aggregate_segment_weather(pts_wx)
            seg_method = seg_samples.get(i - 1, ("great_circle", []))[0]

            # Representative stop weather (last point of segment = arrival at stop i)
            stop_wx = pts_wx[-1] if pts_wx else None
            base_stop["weather"] = stop_wx
            base_stop["fog_risk"] = wx_agg.get("fog_risk", "UNKNOWN")

            # Run ML model even for actual replay stops so GRU hidden state stays synchronized
            dep_eff = (dep_dt + timedelta(minutes=cur_delay)) if dep_dt else now_ist()
            if ml_service.loaded:
                fvec, degraded, notes = ml_service.build_feature_vector(
                    train_number=train_number,
                    category=info["category"],
                    station_code=prev_s["code"],
                    next_station=s["code"],
                    seq=s["seq"],
                    dep_dt_ist=dep_eff,
                    scheduled_run_min=run_min,
                    current_delay_min=cur_delay,
                    prev_1_delay_min=p1_delay,
                    prev_2_delay_min=p2_delay,
                    wx_agg=wx_agg,
                    cum_prev_fog_exposure_min=cum_fog,
                    position_method=seg_method,
                )
                pred = ml_service.predict_step(fvec, gru_hist)
                if degraded and notes:
                    warnings.append(f"Train {train_number} {prev_s['code']}->{s['code']}: {notes[0]}")
            else:
                raise RuntimeError("WinterShield ML models are unavailable; cannot generate predictions.")

            is_actual = anchor_stop_idx is not None and i <= anchor_stop_idx and s["code"] in obs_map
            if is_actual:
                o = obs_map[s["code"]]
                act_del = o.get("arrival_delay_min")
                if act_del is None:
                    act_del = o.get("departure_delay_min")
                if act_del is not None:
                    eff_delay = float(act_del)
                    base_stop["actual_delay_min"] = round(eff_delay, 1)
                    base_stop["actual_arrival"] = o.get("actual_arrival") or (
                        iso(sa + timedelta(minutes=eff_delay)) if sa else None
                    )
                    base_stop["predicted_delay_min"] = pred["predicted_delay_min"]
                    base_stop["p90_delay_min"] = pred["p90_delay_min"]
                    base_stop["sigma_min"] = 0.0
                    base_stop["predicted_arrival"] = base_stop["actual_arrival"]
                    base_stop["predicted_departure"] = o.get("actual_departure") or (
                        iso(sd + timedelta(minutes=eff_delay)) if sd else None
                    )
                    base_stop["status"] = "ACTUAL"
                    base_stop["provenance"] = "REPLAY / SIMULATED"
                    base_stop["model_breakdown"] = pred["model_breakdown"]
                    p2_delay, p1_delay, cur_delay = p1_delay, cur_delay, eff_delay
                    last_sigma = settings.min_sigma_min
                else:
                    is_actual = False

            if not is_actual:
                eff_delay = float(pred["predicted_delay_min"])
                sigma = float(pred["sigma_min"])
                # Grow uncertainty slightly for multi-step horizon
                steps_ahead = max(1, i - (anchor_stop_idx if anchor_stop_idx is not None else sim_start))
                horizon_sigma = round(sigma * (1.0 + 0.08 * (steps_ahead - 1)), 1)
                base_stop["predicted_delay_min"] = pred["predicted_delay_min"]
                base_stop["p90_delay_min"] = pred["p90_delay_min"]
                base_stop["sigma_min"] = horizon_sigma
                base_stop["predicted_arrival"] = iso(sa + timedelta(minutes=eff_delay)) if sa else None
                base_stop["predicted_departure"] = iso(sd + timedelta(minutes=eff_delay)) if sd else None
                base_stop["status"] = "PREDICTED"
                base_stop["provenance"] = prov_pred
                base_stop["model_breakdown"] = pred["model_breakdown"]
                p2_delay, p1_delay, cur_delay = p1_delay, cur_delay, eff_delay
                last_sigma = horizon_sigma

            if wx_agg.get("available"):
                cum_fog += float(wx_agg.get("fog_high_pct", 0.0)) * run_min
            stop_forecasts.append(base_stop)

        # Filter geometry to passenger journey segment for cleaner maps
        journey_geom = route["geometry"][b_idx:a_idx] if route["geometry"] else []
        train_forecast = {
            "role": role,
            "train_number": info["train_number"],
            "train_name": info["train_name"],
            "category": info["category"],
            "start_date": start_date.isoformat(),
            "board_code": board_code.upper(),
            "alight_code": alight_code.upper(),
            "current_index": anchor_stop_idx if anchor_stop_idx is not None else b_idx,
            "stops": stop_forecasts,
            "geometry": journey_geom,
            "provenance": prov_pred,
        }
        return train_forecast, all_wx_points, list(dict.fromkeys(warnings))

    @staticmethod
    def _summarize_weather(points: list[dict[str, Any]]) -> dict[str, Any]:
        valid = [p for p in points if p.get("temperature") is not None]
        if not valid:
            return {
                "min_visibility_m": None,
                "max_humidity": None,
                "min_dew_depression": None,
                "fog_point_ratio": None,
                "max_wind_speed": None,
                "points": len(points),
                "source": "UNAVAILABLE",
            }
        vis = [p["visibility_m"] for p in valid if p.get("visibility_m") is not None]
        hums = [p["humidity"] for p in valid if p.get("humidity") is not None]
        dds = [p["dew_depression"] for p in valid if p.get("dew_depression") is not None]
        winds = [p["wind_speed"] for p in valid if p.get("wind_speed") is not None]
        foggy = sum(1 for p in valid if p.get("fog_risk") in ("HIGH", "MEDIUM"))
        sources = {p.get("source") for p in valid}
        src = (
            "OPEN-METEO FORECAST"
            if "OPEN-METEO FORECAST" in sources
            else ("OPEN-METEO HISTORICAL" if "OPEN-METEO HISTORICAL" in sources else "CACHED")
        )
        return {
            "min_visibility_m": round(min(vis), 0) if vis else None,
            "max_humidity": round(max(hums), 1) if hums else None,
            "min_dew_depression": round(min(dds), 2) if dds else None,
            "fog_point_ratio": round(foggy / len(valid), 3),
            "max_wind_speed": round(max(winds), 1) if winds else None,
            "points": len(valid),
            "source": src,
        }

    def assess_journey(
        self,
        req: dict[str, Any],
        *,
        mode: str = "LIVE",
        start_date_a: Optional[date] = None,
        start_date_b: Optional[date] = None,
        obs_a: Optional[dict[str, dict[str, Any]]] = None,
        obs_b: Optional[dict[str, dict[str, Any]]] = None,
        anchor_a: Optional[int] = None,
        anchor_b: Optional[int] = None,
        persist: bool = True,
    ) -> dict[str, Any]:
        jd = date.fromisoformat(req["journey_date"])
        train_a_num = req["train_a"]
        train_b_num = req.get("train_b")
        boarding = req["boarding"]
        interchange = req.get("interchange")
        destination = req["destination"]
        transfer_min = int(req.get("transfer_min", settings.default_transfer_min))

        single_train = not bool(train_b_num)
        alight_a = destination if single_train else (interchange or destination)

        route_a = railway_service.get_route(train_a_num, include_geometry=False)
        if not route_a:
            raise ValueError(f"Incoming train {train_a_num} was not found in the timetable dataset.")
        sd_a = start_date_a or self._resolve_train_start_date(route_a["stops"], boarding, jd)

        tf_a, wx_a, warn_a = self.forecast_train(
            role="A",
            train_number=train_a_num,
            start_date=sd_a,
            board_code=boarding,
            alight_code=alight_a,
            actual_observations=obs_a,
            anchor_stop_idx=anchor_a,
            mode=mode,
        )

        # Locate Train A's arrival at interchange
        stop_a_x = next((s for s in tf_a["stops"] if s["code"] == alight_a), None)
        pred_arr_a = parse_iso(stop_a_x["predicted_arrival"]) if (stop_a_x and stop_a_x.get("predicted_arrival")) else None
        sched_arr_a = parse_iso(stop_a_x["scheduled_arrival"]) if (stop_a_x and stop_a_x.get("scheduled_arrival")) else None
        sigma_a = stop_a_x.get("sigma_min") if stop_a_x else None

        tf_b = None
        wx_b: list[dict[str, Any]] = []
        warn_b: list[str] = []
        pred_dep_b = None
        sched_dep_b = None
        sigma_b = None

        if not single_train:
            if not interchange:
                raise ValueError("Interchange station is required when specifying a connecting train.")
            route_b = railway_service.get_route(train_b_num, include_geometry=False)
            if not route_b:
                raise ValueError(f"Connecting train {train_b_num} was not found in the timetable dataset.")

            # Resolve Train B's start_date so its departure at interchange aligns on or right after Train A's arrival
            if start_date_b is not None:
                sd_b = start_date_b
            else:
                ref_dt = sched_arr_a or datetime.combine(jd, datetime.min.time(), IST)
                sd_b_cand = self._resolve_train_start_date(route_b["stops"], interchange, ref_dt.date())
                b_stop = next((s for s in route_b["stops"] if s["code"] == interchange), None)
                if b_stop and b_stop.get("sched_dep"):
                    b_dep = combine(sd_b_cand, b_stop["day"], b_stop["sched_dep"])
                    if b_dep and b_dep < ref_dt - timedelta(hours=2):
                        sd_b_cand = sd_b_cand + timedelta(days=1)
                sd_b = sd_b_cand

            tf_b, wx_b, warn_b = self.forecast_train(
                role="B",
                train_number=train_b_num,
                start_date=sd_b,
                board_code=interchange,
                alight_code=destination,
                actual_observations=obs_b,
                anchor_stop_idx=anchor_b,
                mode=mode,
            )
            stop_b_x = next((s for s in tf_b["stops"] if s["code"] == interchange), None)
            pred_dep_b = (
                parse_iso(stop_b_x["predicted_departure"])
                if (stop_b_x and stop_b_x.get("predicted_departure"))
                else None
            )
            sched_dep_b = (
                parse_iso(stop_b_x["scheduled_departure"])
                if (stop_b_x and stop_b_x.get("scheduled_departure"))
                else None
            )
            sigma_b = stop_b_x.get("sigma_min") if stop_b_x else None

        inputs_prov = {
            "train_a_arrival": stop_a_x["provenance"] if stop_a_x else "UNAVAILABLE",
            "train_b_departure": (
                next((s["provenance"] for s in tf_b["stops"] if s["code"] == interchange), "UNAVAILABLE")
                if tf_b
                else None
            ),
            "transfer_min": "USER CONFIGURED",
        }
        conn = connection_service.evaluate(
            pred_arr_a=pred_arr_a,
            pred_dep_b=pred_dep_b,
            sched_arr_a=sched_arr_a,
            sched_dep_b=sched_dep_b,
            sigma_a=sigma_a,
            sigma_b=sigma_b,
            transfer_min=transfer_min,
            inputs_provenance=inputs_prov,
            single_train=single_train,
        )

        all_wx = wx_a + wx_b
        wx_summary = self._summarize_weather(all_wx)
        explanation = self._build_explanation(tf_a, tf_b, stop_a_x, conn, wx_summary, single_train)

        journey_id = str(uuid.uuid4())
        assessment = {
            "journey_id": journey_id,
            "created_at": iso(now_ist()),
            "mode": mode,
            "request": req,
            "train_a": tf_a,
            "train_b": tf_b,
            "connection": conn,
            "weather_summary": wx_summary,
            "weather_points": all_wx,
            "explanation": explanation,
            "warnings": warn_a + warn_b,
            "model": {
                "name": "Stacked Ensemble",
                "version": settings.model_version,
                "status": "loaded" if ml_service.loaded else "unavailable",
            },
        }
        if persist:
            try:
                journey_repo.save_journey(
                    journey_id=journey_id,
                    mode=mode,
                    request_data=req,
                    risk=conn["risk"],
                    margin_min=conn["margin_min"],
                    assessment=assessment,
                )
            except Exception as e:
                log.warning("Failed to persist journey %s: %s", journey_id, e)
        return assessment

    @staticmethod
    def _build_explanation(
        tf_a: dict[str, Any],
        tf_b: Optional[dict[str, Any]],
        stop_a_x: Optional[dict[str, Any]],
        conn: dict[str, Any],
        wx_summary: dict[str, Any],
        single_train: bool,
    ) -> list[str]:
        lines: list[str] = []
        if stop_a_x and stop_a_x.get("predicted_delay_min") is not None:
            lines.append(
                f"Train {tf_a['train_number']} ({tf_a['train_name']}) is projected to arrive at "
                f"{stop_a_x['name']} ({stop_a_x['code']}) with a {stop_a_x['predicted_delay_min']:+.1f} min delay "
                f"(P90 worst-case: {stop_a_x.get('p90_delay_min', 0):+.1f} min)."
            )
        if not single_train and tf_b and conn.get("margin_min") is not None:
            prob_pct = round((conn.get("miss_probability") or 0.0) * 100, 1)
            lines.append(
                f"After accounting for {conn['transfer_min']} min platform transfer, your connection margin to "
                f"Train {tf_b['train_number']} is {conn['margin_min']:+.1f} min (±{conn['combined_sigma_min']:.1f} min combined σ) "
                f"— classified as {conn['risk']} ({prob_pct}% miss probability)."
            )
            if conn.get("scheduled_margin_min") is not None:
                delta = round(conn["margin_min"] - conn["scheduled_margin_min"], 1)
                if abs(delta) >= 1.0:
                    direction = "eroded" if delta < 0 else "expanded"
                    lines.append(
                        f"Scheduled timetable buffer was {conn['scheduled_margin_min']:+.1f} min; "
                        f"predicted delays {direction} your margin by {abs(delta):.1f} min."
                    )
        if wx_summary.get("fog_point_ratio") is not None:
            pct = round(wx_summary["fog_point_ratio"] * 100, 1)
            if pct > 0:
                lines.append(
                    f"Weather along the corridor shows {pct}% of 20-minute route points under MEDIUM/HIGH fog risk "
                    f"(max humidity {wx_summary.get('max_humidity')}%, min dew-point depression {wx_summary.get('min_dew_depression')}°C)."
                )
            else:
                lines.append("Corridor weather points show LOW fog risk along the modelled route segments.")
        return lines


prediction_engine = PredictionEngine()
