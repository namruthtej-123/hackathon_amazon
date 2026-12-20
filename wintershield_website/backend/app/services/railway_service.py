"""Railway train lookup, route construction, and historical status service.
Explicitly separates timetable/historical data from live-confirmed status."""
from __future__ import annotations

from typing import Any, Optional

from app.repositories.train_repository import train_repo
from app.services.gps_service import gps_service
from app.services.station_service import station_service
from app.utils.validators import norm_train

TYPE_TO_CAT = {
    "RAJDHANI": "RAJ",
    "SHATABDI": "SHT",
    "SUPERFAST": "SUF",
    "MAIL EXPRESS": "MEX",
    "MAIL/EXPRESS": "MEX",
    "EXPRESS": "MEX",
    "PASSENGER": "PAS",
    "GARIB RATH": "GBR",
    "VANDE BHARAT": "VNDB",
}


class RailwayService:
    def get_train(self, train_number: str) -> Optional[dict[str, Any]]:
        tn = norm_train(train_number)
        if not tn:
            return None
        tt = train_repo.get_timetable(tn)
        meta = train_repo.get_meta(tn)
        if not tt and not meta:
            return None
        stops = tt.get("stops", []) if tt else []
        cat = (meta or {}).get("category") or TYPE_TO_CAT.get((tt or {}).get("type_desc", "").upper(), "MEX")
        origin = (
            {"code": stops[0]["code"], "name": stops[0]["name"]}
            if stops
            else {"code": (tt or {}).get("source", ""), "name": (tt or {}).get("source_name", "")}
        )
        dest = (
            {"code": stops[-1]["code"], "name": stops[-1]["name"]}
            if stops
            else {"code": (tt or {}).get("destination", ""), "name": (tt or {}).get("destination_name", "")}
        )
        history = (
            {
                "runs": meta["runs"],
                "first_date": meta["first_date"],
                "last_date": meta["last_date"],
                "mean_final_delay_min": meta["mean_final_delay_min"],
            }
            if meta
            else None
        )
        return {
            "train_number": tn,
            "train_name": (tt or {}).get("train_name") or (meta or {}).get("train_name") or f"TRAIN {tn}",
            "category": cat,
            "origin": origin,
            "destination": dest,
            "running_days": (tt or {}).get("days_of_run") or "Unknown",
            "stops_count": len(stops),
            "source": "TIMETABLE/DATASET ESTIMATE ONLY",
            "history": history,
        }

    def get_route(self, train_number: str, include_geometry: bool = True) -> Optional[dict[str, Any]]:
        tn = norm_train(train_number)
        if not tn:
            return None
        tt = train_repo.get_timetable(tn)
        if not tt:
            return None
        stops_out = []
        codes = []
        for s in tt.get("stops", []):
            code = s["code"]
            codes.append(code)
            coords = station_service.coords(code)
            stops_out.append(
                {
                    "seq": s["seq"],
                    "code": code,
                    "name": s["name"],
                    "lat": coords[0] if coords else None,
                    "lon": coords[1] if coords else None,
                    "sched_arr": s["sta"],
                    "sched_dep": s["std"],
                    "day": s["day"],
                    "distance_km": s["distance_km"],
                    "halt_min": s["halt_min"],
                }
            )
        geom = gps_service.route_geometry(codes) if include_geometry else []
        return {
            "train_number": tn,
            "train_name": tt.get("train_name") or f"TRAIN {tn}",
            "stops": stops_out,
            "geometry": geom,
            "provenance": "TIMETABLE/DATASET ESTIMATE ONLY",
        }

    def get_status(self, train_number: str) -> Optional[dict[str, Any]]:
        tn = norm_train(train_number)
        if not tn:
            return None
        if not train_repo.get_timetable(tn) and not train_repo.get_meta(tn):
            return None
        hist = train_repo.get_history_stats(tn)
        return {
            "train_number": tn,
            "live_available": False,
            "provenance": "TIMETABLE/DATASET ESTIMATE ONLY",
            "message": (
                "No live Indian Railways NTES running-status feed is connected. "
                "Showing historical delay statistics from the verified dataset; "
                "use Replay mode for real recorded operational runs."
            ),
            "historical": hist,
        }

    def get_samples(self) -> dict[str, Any]:
        return train_repo.scenarios_data

    def get_scenario(self, scenario_id: str) -> Optional[dict[str, Any]]:
        for sc in train_repo.scenarios_data.get("scenarios", []):
            if sc.get("id") == scenario_id:
                return sc
        return None


railway_service = RailwayService()
