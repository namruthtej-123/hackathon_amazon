"""Timetable-derived alternative journey search when a passenger's connection is risky.
Searches verified NTES schedules only — never invents trains or seat availability."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Optional

from app.config import settings
from app.repositories.train_repository import train_repo
from app.services.connection_service import connection_service
from app.services.railway_service import railway_service
from app.utils.datetime_utils import IST, combine, iso, minutes_between, parse_iso


class AlternativeService:
    def find_alternatives(
        self,
        req: dict[str, Any],
        *,
        pred_arr_a: Optional[datetime] = None,
        sigma_a: float = 8.0,
        limit: int = 6,
    ) -> dict[str, Any]:
        train_a_num = req["train_a"]
        train_b_num = req.get("train_b")
        boarding = req["boarding"].upper()
        interchange = (req.get("interchange") or "").upper()
        destination = req["destination"].upper()
        transfer_min = int(req.get("transfer_min", settings.default_transfer_min))
        jd = date.fromisoformat(req["journey_date"])

        criteria = [
            "1. Verified NTES timetable services only (no invented trains or seat availability)",
            "2. Connecting departure after Train A's predicted arrival + required transfer time",
            "3. Ranked by lowest missed-connection probability, then earliest destination arrival",
        ]

        # Determine Train A's arrival at interchange (or earliest departure if provided)
        if req.get("earliest_departure"):
            earliest_ref = parse_iso(req["earliest_departure"])
        elif pred_arr_a is not None:
            earliest_ref = pred_arr_a
        else:
            tt_a = train_repo.get_timetable(train_a_num)
            earliest_ref = datetime.combine(jd, datetime.min.time(), IST)
            if tt_a and interchange:
                st_b = next((s for s in tt_a["stops"] if s["code"] == boarding), None)
                st_x = next((s for s in tt_a["stops"] if s["code"] == interchange), None)
                if st_b and st_x and st_x.get("sta"):
                    sd_a = jd - timedelta(days=max(st_b["day"], 1) - 1)
                    cand = combine(sd_a, st_x["day"], st_x["sta"])
                    if cand:
                        earliest_ref = cand

        candidates: list[dict[str, Any]] = []
        search_stations = [interchange] if interchange else []

        # Also check other common interchange stops along Train A after boarding
        tt_a = train_repo.get_timetable(train_a_num)
        a_stops_map: dict[str, dict[str, Any]] = {}
        sd_a = jd
        if tt_a:
            b_idx = next((i for i, s in enumerate(tt_a["stops"]) if s["code"] == boarding), None)
            if b_idx is not None:
                sd_a = jd - timedelta(days=max(tt_a["stops"][b_idx]["day"], 1) - 1)
                for s in tt_a["stops"][b_idx + 1 :]:
                    a_stops_map[s["code"]] = s
                    if s["code"] not in search_stations and s["code"] != destination and len(search_stations) < 4:
                        if len(train_repo.station_trains.get(s["code"], [])) >= 20:
                            search_stations.append(s["code"])

        # 1) Direct alternatives from boarding -> destination
        for tn, idx_b in train_repo.station_trains.get(boarding, []):
            if tn == train_a_num:
                continue
            tt = train_repo.get_timetable(tn)
            if not tt:
                continue
            stops = tt["stops"]
            idx_d = next((j for j in range(idx_b + 1, len(stops)) if stops[j]["code"] == destination), None)
            if idx_d is None:
                continue
            sb, sd_st = stops[idx_b], stops[idx_d]
            if not sb.get("std") or not sd_st.get("sta"):
                continue
            train_sd = jd - timedelta(days=max(sb["day"], 1) - 1)
            dep_dt = combine(train_sd, sb["day"], sb["std"])
            arr_dt = combine(train_sd, sd_st["day"], sd_st["sta"])
            if not dep_dt or not arr_dt or arr_dt <= dep_dt:
                continue
            dur = round(minutes_between(dep_dt, arr_dt), 1)
            hist_delay = self._hist_mean_delay(tn, destination)
            candidates.append(
                {
                    "legs": [
                        {
                            "train_number": tn,
                            "train_name": tt["train_name"],
                            "from": boarding,
                            "from_name": sb["name"],
                            "to": destination,
                            "to_name": sd_st["name"],
                            "departure": iso(dep_dt),
                            "arrival": iso(arr_dt),
                        }
                    ],
                    "interchange": None,
                    "departure": iso(dep_dt),
                    "arrival": iso(arr_dt),
                    "duration_min": dur,
                    "transfer_min": 0,
                    "margin_min": None,
                    "expected_delay_min": hist_delay,
                    "risk": "SAFE",
                    "miss_probability": 0.0,
                    "provenance": "TIMETABLE/DATASET ESTIMATE ONLY",
                    "score_explanation": "Direct single-train service from boarding to destination (zero transfer risk).",
                    "_sort_key": (0.0, arr_dt.timestamp()),
                }
            )

        # 2) Alternative connecting trains from interchange (or another stop along Train A) -> destination
        for x_code in search_stations:
            if not x_code:
                continue
            arr_at_x = earliest_ref
            if x_code != interchange and x_code in a_stops_map and a_stops_map[x_code].get("sta"):
                c = combine(sd_a, a_stops_map[x_code]["day"], a_stops_map[x_code]["sta"])
                if c:
                    arr_at_x = c
            for tn, idx_x in train_repo.station_trains.get(x_code, []):
                if tn in (train_a_num, train_b_num):
                    continue
                tt = train_repo.get_timetable(tn)
                if not tt:
                    continue
                stops = tt["stops"]
                idx_d = next((j for j in range(idx_x + 1, len(stops)) if stops[j]["code"] == destination), None)
                if idx_d is None:
                    continue
                sx, sd_st = stops[idx_x], stops[idx_d]
                if not sx.get("std") or not sd_st.get("sta"):
                    continue
                base_sd = arr_at_x.date() - timedelta(days=max(sx["day"], 1) - 1)
                dep_dt = combine(base_sd, sx["day"], sx["std"])
                if dep_dt is None:
                    continue
                if dep_dt < arr_at_x:
                    base_sd = base_sd + timedelta(days=1)
                    dep_dt = combine(base_sd, sx["day"], sx["std"])
                arr_dt = combine(base_sd, sd_st["day"], sd_st["sta"])
                if not dep_dt or not arr_dt or arr_dt <= dep_dt:
                    continue
                wait_min = minutes_between(arr_at_x, dep_dt)
                if not (transfer_min <= wait_min <= 480):
                    continue
                hist_b = self._hist_mean_delay(tn, x_code)
                conn = connection_service.evaluate(
                    pred_arr_a=arr_at_x,
                    pred_dep_b=dep_dt + timedelta(minutes=hist_b or 0.0),
                    sched_arr_a=arr_at_x,
                    sched_dep_b=dep_dt,
                    sigma_a=sigma_a,
                    sigma_b=settings.min_sigma_min * 3,
                    transfer_min=transfer_min,
                    inputs_provenance={"train_b_departure": "TIMETABLE/DATASET ESTIMATE ONLY"},
                )
                miss_p = conn["miss_probability"] if conn["miss_probability"] is not None else 0.5
                candidates.append(
                    {
                        "legs": [
                            {
                                "train_number": tn,
                                "train_name": tt["train_name"],
                                "from": x_code,
                                "from_name": sx["name"],
                                "to": destination,
                                "to_name": sd_st["name"],
                                "departure": iso(dep_dt),
                                "arrival": iso(arr_dt),
                            }
                        ],
                        "interchange": x_code,
                        "departure": iso(dep_dt),
                        "arrival": iso(arr_dt),
                        "duration_min": round(minutes_between(dep_dt, arr_dt), 1),
                        "transfer_min": transfer_min,
                        "margin_min": conn["margin_min"],
                        "expected_delay_min": hist_b,
                        "risk": conn["risk"],
                        "miss_probability": conn["miss_probability"],
                        "provenance": "TIMETABLE/DATASET ESTIMATE ONLY",
                        "score_explanation": (
                            f"Departs {x_code} {wait_min:.0f} min after Train A's projected arrival "
                            f"(margin {conn['margin_min']:+.1f} min, {conn['risk']})."
                        ),
                        "_sort_key": (miss_p, arr_dt.timestamp()),
                    }
                )

        # Deduplicate by primary train number and rank
        seen = set()
        ranked = []
        for c in sorted(candidates, key=lambda x: x["_sort_key"]):
            key = (c["legs"][0]["train_number"], c["interchange"])
            if key in seen:
                continue
            seen.add(key)
            c.pop("_sort_key", None)
            c["rank"] = len(ranked) + 1
            ranked.append(c)
            if len(ranked) >= limit:
                break

        msg = None
        if not ranked:
            msg = (
                f"No verified alternative trains found from {interchange or boarding} to {destination} "
                f"within an 8-hour window after Train A's projected arrival in the local NTES timetable."
            )
        return {"alternatives": ranked, "criteria": criteria, "message": msg}

    @staticmethod
    def _hist_mean_delay(train_number: str, station_code: str) -> Optional[float]:
        for row in train_repo.get_history_stats(train_number):
            if row["code"] == station_code:
                return row["mean_arrival_delay_min"]
        return None


alternative_service = AlternativeService()
