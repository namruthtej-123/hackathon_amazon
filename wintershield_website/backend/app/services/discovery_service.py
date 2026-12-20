"""Automatic Direct & Connecting-Train Journey Discovery Service.

Allows an ordinary passenger to enter ONLY:
  - Source station (code or name)
  - Destination station (code or name)
  - Journey date (YYYY-MM-DD)
  - Optional preferred departure time (HH:MM) & transfer time (min)

Automatically discovers direct trains AND multi-hub 1-transfer connecting journeys
(Station A -> Intermediate Hub B -> Station C), evaluates deterministic transfer
buffers and historical delay reliability, ranks options transparently, and attaches
honest seat-availability metadata.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Optional

from app.config import settings
from app.repositories.train_repository import train_repo
from app.services.availability_service import availability_service
from app.services.connection_service import connection_service
from app.services.station_service import station_service
from app.utils.datetime_utils import IST, combine, iso, minutes_between

WEEKDAY_ABBR = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _runs_on_date(days_of_run: Any, train_start_date: date) -> bool:
    """Check whether a train operates on `train_start_date` based on `days_of_run`."""
    if not days_of_run:
        return True
    s = str(days_of_run).strip()
    if not s or s.lower() in ("daily", "all", "all days", "1111111"):
        return True
    wd = WEEKDAY_ABBR[train_start_date.weekday()]
    # Handles formats like "Mon,Wed,Fri", "M,T,W,T,F,S,S", or "1010101"
    if len(s) == 7 and set(s) <= {"0", "1"}:
        return s[train_start_date.weekday()] == "1"
    return wd.lower() in s.lower()


def _resolve_station(query: str) -> tuple[str, str]:
    """Resolve a user-entered station code or name to (CODE, NAME)."""
    q = (query or "").strip()
    if not q:
        raise ValueError("Station cannot be empty.")
    up = q.upper()
    if up in train_repo.station_trains or up in station_service.by_code:
        st = station_service.get(up)
        name = (st["name"] if st else None) or train_repo.station_names.get(up) or up
        return up, name
    matches = station_service.search(q, limit=1)
    if matches:
        return matches[0]["code"], matches[0]["name"]
    # Fallback substring match on timetable station names
    q_low = q.lower()
    for code, name in train_repo.station_names.items():
        if q_low in name.lower():
            return code, name
    raise ValueError(f"Station '{query}' was not found in the verified Indian Railways station dataset.")


def _hist_delay_and_reliability(train_number: str, station_code: str) -> tuple[Optional[float], Optional[float], Optional[int]]:
    """Return (mean_delay_min, p90_delay_min, runs) from historical delay stats."""
    for row in train_repo.get_history_stats(train_number):
        if row["code"] == station_code:
            return (
                row.get("mean_arrival_delay_min"),
                row.get("p90_arrival_delay_min"),
                row.get("runs"),
            )
    meta = train_repo.get_meta(train_number)
    if meta and meta.get("mean_final_delay_min") is not None:
        m = float(meta["mean_final_delay_min"])
        return m, max(m + 15.0, m * 1.4), meta.get("runs")
    return None, None, None


def _reliability_label(mean_delay: Optional[float], runs: Optional[int]) -> str:
    if mean_delay is None:
        return "Schedule only (no historical delay record)"
    if mean_delay <= 10:
        return f"High reliability (avg {mean_delay:+.0f} min across {runs or 0} runs)"
    if mean_delay <= 30:
        return f"Moderate reliability (avg {mean_delay:+.0f} min across {runs or 0} runs)"
    return f"Delay-prone (avg {mean_delay:+.0f} min across {runs or 0} runs)"


class DiscoveryService:
    def discover(
        self,
        *,
        source: str,
        destination: str,
        journey_date: str,
        preferred_departure: Optional[str] = None,
        transfer_min: int = 15,
        max_wait_min: int = 480,
        limit: int = 8,
    ) -> dict[str, Any]:
        src_code, src_name = _resolve_station(source)
        dst_code, dst_name = _resolve_station(destination)
        if src_code == dst_code:
            raise ValueError("Source and destination stations must be different.")

        jd = date.fromisoformat(journey_date)
        pref_dt: Optional[datetime] = None
        if preferred_departure and ":" in preferred_departure:
            pref_dt = combine(jd, 1, preferred_departure)

        src_trains = train_repo.station_trains.get(src_code, [])
        dst_trains = train_repo.station_trains.get(dst_code, [])

        # ---------------------------------------------------------------- 1. Direct trains
        direct_candidates: list[dict[str, Any]] = []
        for tn, idx_s in src_trains:
            tt = train_repo.get_timetable(tn)
            if not tt:
                continue
            stops = tt.get("stops", [])
            idx_d = next((j for j in range(idx_s + 1, len(stops)) if stops[j]["code"] == dst_code), None)
            if idx_d is None:
                continue
            ss, sd_st = stops[idx_s], stops[idx_d]
            dep_str = ss.get("std") or ss.get("sta")
            arr_str = sd_st.get("sta") or sd_st.get("std")
            if not dep_str or not arr_str:
                continue
            train_sd = jd - timedelta(days=max(int(ss.get("day") or 1), 1) - 1)
            if not _runs_on_date(tt.get("days_of_run"), train_sd):
                continue
            dep_dt = combine(train_sd, ss["day"], dep_str)
            arr_dt = combine(train_sd, sd_st["day"], arr_str)
            if not dep_dt or not arr_dt or arr_dt <= dep_dt:
                continue
            if pref_dt and dep_dt < pref_dt - timedelta(minutes=30):
                continue

            dur_min = round(minutes_between(dep_dt, arr_dt), 1)
            mean_d, p90_d, runs = _hist_delay_and_reliability(tn, dst_code)
            pred_arr = arr_dt + timedelta(minutes=mean_d or 0.0)
            avail = availability_service.get_availability(
                train_number=tn,
                train_name=tt.get("train_name", ""),
                source=src_code,
                destination=dst_code,
                journey_date=journey_date,
            )
            direct_candidates.append(
                {
                    "type": "DIRECT",
                    "legs": [
                        {
                            "train_number": tn,
                            "train_name": tt.get("train_name") or f"Train {tn}",
                            "from": src_code,
                            "from_name": ss.get("name") or src_name,
                            "to": dst_code,
                            "to_name": sd_st.get("name") or dst_name,
                            "scheduled_departure": iso(dep_dt),
                            "scheduled_arrival": iso(arr_dt),
                            "predicted_arrival": iso(pred_arr),
                            "expected_delay_min": round(mean_d, 1) if mean_d is not None else None,
                            "p90_delay_min": round(p90_d, 1) if p90_d is not None else None,
                            "reliability": _reliability_label(mean_d, runs),
                            "availability": avail,
                        }
                    ],
                    "interchange": None,
                    "interchange_name": None,
                    "departure": iso(dep_dt),
                    "arrival": iso(arr_dt),
                    "predicted_arrival": iso(pred_arr),
                    "duration_min": dur_min,
                    "wait_min": 0,
                    "transfer_min": 0,
                    "transfer_buffer_min": None,
                    "expected_delay_min": round(mean_d, 1) if mean_d is not None else None,
                    "risk": "SAFE",
                    "miss_probability": 0.0,
                    "explanation": (
                        f"Direct train from {src_name} to {dst_name} with zero transfer risk"
                        + (f" (historical average arrival delay {mean_d:+.0f} min)." if mean_d is not None else ".")
                    ),
                    "provenance": "TIMETABLE/DATASET ESTIMATE ONLY",
                    "assess_request": {
                        "train_a": tn,
                        "train_b": None,
                        "boarding": src_code,
                        "interchange": None,
                        "destination": dst_code,
                        "journey_date": journey_date,
                        "transfer_min": transfer_min,
                    },
                    "_sort": (dur_min, dep_dt.timestamp()),
                }
            )

        direct_candidates.sort(key=lambda x: x["_sort"])
        direct_out = []
        for idx, item in enumerate(direct_candidates[:limit], 1):
            item.pop("_sort", None)
            item["rank"] = idx
            direct_out.append(item)

        # ---------------------------------------------------------------- 2. Automatic 1-transfer discovery
        # Build reverse map: hub_code -> list of (train_b, idx_hub_b, idx_dst) that reach dst_code
        hub_to_dest: dict[str, list[tuple[str, int, int]]] = defaultdict(list)
        for tn_b, idx_d in dst_trains:
            tt_b = train_repo.get_timetable(tn_b)
            if not tt_b:
                continue
            stops_b = tt_b.get("stops", [])
            for j in range(0, idx_d):
                h_code = stops_b[j]["code"]
                if h_code != src_code and h_code != dst_code:
                    hub_to_dest[h_code].append((tn_b, j, idx_d))

        connecting_raw: list[dict[str, Any]] = []
        # Scan trains departing source and match against hubs that have onward trains to destination
        for tn_a, idx_s in src_trains:
            tt_a = train_repo.get_timetable(tn_a)
            if not tt_a:
                continue
            stops_a = tt_a.get("stops", [])
            ss_a = stops_a[idx_s]
            dep_a_str = ss_a.get("std") or ss_a.get("sta")
            if not dep_a_str:
                continue
            sd_a = jd - timedelta(days=max(int(ss_a.get("day") or 1), 1) - 1)
            if not _runs_on_date(tt_a.get("days_of_run"), sd_a):
                continue
            dep_a_dt = combine(sd_a, ss_a["day"], dep_a_str)
            if not dep_a_dt:
                continue
            if pref_dt and dep_a_dt < pref_dt - timedelta(minutes=30):
                continue

            for idx_h in range(idx_s + 1, len(stops_a)):
                sh_a = stops_a[idx_h]
                hub = sh_a["code"]
                if hub == dst_code or hub not in hub_to_dest:
                    continue
                arr_a_str = sh_a.get("sta") or sh_a.get("std")
                if not arr_a_str:
                    continue
                sched_arr_a = combine(sd_a, sh_a["day"], arr_a_str)
                if not sched_arr_a or sched_arr_a <= dep_a_dt:
                    continue

                mean_a, p90_a, runs_a = _hist_delay_and_reliability(tn_a, hub)
                delay_a = mean_a if mean_a is not None else 0.0
                pred_arr_a = sched_arr_a + timedelta(minutes=delay_a)
                sigma_a = max(settings.min_sigma_min, ((p90_a - delay_a) / 1.2816) if (p90_a is not None and p90_a > delay_a) else 10.0)

                # Limit onward checks per (train_a, hub) for speed
                for tn_b, idx_hb, idx_db in hub_to_dest[hub][:40]:
                    if tn_b == tn_a:
                        continue
                    tt_b = train_repo.get_timetable(tn_b)
                    if not tt_b:
                        continue
                    stops_b = tt_b.get("stops", [])
                    sh_b, sd_b_st = stops_b[idx_hb], stops_b[idx_db]
                    dep_b_str = sh_b.get("std") or sh_b.get("sta")
                    arr_b_str = sd_b_st.get("sta") or sd_b_st.get("std")
                    if not dep_b_str or not arr_b_str:
                        continue

                    base_sd_b = sched_arr_a.date() - timedelta(days=max(int(sh_b.get("day") or 1), 1) - 1)
                    sched_dep_b = combine(base_sd_b, sh_b["day"], dep_b_str)
                    if not sched_dep_b:
                        continue
                    if sched_dep_b < sched_arr_a:
                        base_sd_b = base_sd_b + timedelta(days=1)
                        sched_dep_b = combine(base_sd_b, sh_b["day"], dep_b_str)
                    if not sched_dep_b or not _runs_on_date(tt_b.get("days_of_run"), base_sd_b):
                        continue

                    wait_min = minutes_between(sched_arr_a, sched_dep_b)
                    if not (transfer_min <= wait_min <= max_wait_min):
                        continue

                    sched_arr_b = combine(base_sd_b, sd_b_st["day"], arr_b_str)
                    if not sched_arr_b or sched_arr_b <= sched_dep_b:
                        continue

                    total_dur = round(minutes_between(dep_a_dt, sched_arr_b), 1)
                    mean_b, p90_b, runs_b = _hist_delay_and_reliability(tn_b, hub)
                    delay_b = mean_b if mean_b is not None else 0.0
                    pred_dep_b = sched_dep_b + timedelta(minutes=delay_b)
                    sigma_b = max(settings.min_sigma_min, ((p90_b - delay_b) / 1.2816) if (p90_b is not None and p90_b > delay_b) else 8.0)

                    conn = connection_service.evaluate(
                        pred_arr_a=pred_arr_a,
                        pred_dep_b=pred_dep_b,
                        sched_arr_a=sched_arr_a,
                        sched_dep_b=sched_dep_b,
                        sigma_a=sigma_a,
                        sigma_b=sigma_b,
                        transfer_min=transfer_min,
                        inputs_provenance={
                            "train_a_arrival": "HISTORICAL DATA" if mean_a is not None else "TIMETABLE/DATASET ESTIMATE ONLY",
                            "train_b_departure": "HISTORICAL DATA" if mean_b is not None else "TIMETABLE/DATASET ESTIMATE ONLY",
                        },
                    )
                    risk = conn["risk"]
                    buffer_min = conn["margin_min"]
                    miss_p = conn["miss_probability"] if conn["miss_probability"] is not None else 0.5
                    risk_tier = {"SAFE": 0, "TIGHT": 1, "HIGH_RISK": 2, "MISSED": 3}.get(risk, 4)
                    hub_name = sh_a.get("name") or train_repo.station_names.get(hub) or hub

                    if risk == "SAFE":
                        why = (
                            f"Safe transfer at {hub_name} ({hub}) with a {buffer_min:+.0f}-minute buffer after your "
                            f"{transfer_min}-minute platform walk (scheduled wait {wait_min:.0f} min)."
                        )
                    elif risk == "TIGHT":
                        why = (
                            f"Tight transfer at {hub_name} ({hub}): {buffer_min:+.0f}-minute buffer after accounting for "
                            f"typical incoming delay ({delay_a:+.0f} min) and {transfer_min}-minute transfer."
                        )
                    else:
                        why = (
                            f"Risky transfer at {hub_name} ({hub}): expected incoming delay ({delay_a:+.0f} min) leaves "
                            f"only {buffer_min:+.0f} min buffer for your connecting train."
                        )

                    avail_a = availability_service.get_availability(
                        train_number=tn_a,
                        train_name=tt_a.get("train_name", ""),
                        source=src_code,
                        destination=hub,
                        journey_date=journey_date,
                    )
                    avail_b = availability_service.get_availability(
                        train_number=tn_b,
                        train_name=tt_b.get("train_name", ""),
                        source=hub,
                        destination=dst_code,
                        journey_date=sched_dep_b.date().isoformat(),
                    )

                    connecting_raw.append(
                        {
                            "type": "CONNECTING",
                            "legs": [
                                {
                                    "train_number": tn_a,
                                    "train_name": tt_a.get("train_name") or f"Train {tn_a}",
                                    "from": src_code,
                                    "from_name": ss_a.get("name") or src_name,
                                    "to": hub,
                                    "to_name": hub_name,
                                    "scheduled_departure": iso(dep_a_dt),
                                    "scheduled_arrival": iso(sched_arr_a),
                                    "predicted_arrival": iso(pred_arr_a),
                                    "expected_delay_min": round(mean_a, 1) if mean_a is not None else None,
                                    "reliability": _reliability_label(mean_a, runs_a),
                                    "availability": avail_a,
                                },
                                {
                                    "train_number": tn_b,
                                    "train_name": tt_b.get("train_name") or f"Train {tn_b}",
                                    "from": hub,
                                    "from_name": hub_name,
                                    "to": dst_code,
                                    "to_name": sd_b_st.get("name") or dst_name,
                                    "scheduled_departure": iso(sched_dep_b),
                                    "scheduled_arrival": iso(sched_arr_b),
                                    "predicted_departure": iso(pred_dep_b),
                                    "expected_delay_min": round(mean_b, 1) if mean_b is not None else None,
                                    "reliability": _reliability_label(mean_b, runs_b),
                                    "availability": avail_b,
                                },
                            ],
                            "interchange": hub,
                            "interchange_name": hub_name,
                            "departure": iso(dep_a_dt),
                            "arrival": iso(sched_arr_b),
                            "duration_min": total_dur,
                            "wait_min": round(wait_min, 1),
                            "transfer_min": transfer_min,
                            "transfer_buffer_min": buffer_min,
                            "expected_delay_min": round(delay_a, 1) if mean_a is not None else None,
                            "risk": risk,
                            "miss_probability": conn["miss_probability"],
                            "formula": conn["formula"],
                            "explanation": why,
                            "provenance": "TIMETABLE/DATASET ESTIMATE ONLY",
                            "assess_request": {
                                "train_a": tn_a,
                                "train_b": tn_b,
                                "boarding": src_code,
                                "interchange": hub,
                                "destination": dst_code,
                                "journey_date": journey_date,
                                "transfer_min": transfer_min,
                            },
                            "_sort": (risk_tier, round(miss_p, 2), total_dur, wait_min),
                        }
                    )
                    if len(connecting_raw) >= 1200:
                        break
                if len(connecting_raw) >= 1200:
                    break
            if len(connecting_raw) >= 1200:
                break

        # Rank & ensure hub diversity (at most 2 top options per interchange hub so passengers see multiple hubs)
        connecting_raw.sort(key=lambda x: x["_sort"])
        hub_counts: dict[str, int] = defaultdict(int)
        seen_pairs: set[tuple[str, str, str]] = set()
        connecting_out: list[dict[str, Any]] = []
        for c in connecting_raw:
            pair = (c["legs"][0]["train_number"], c["interchange"], c["legs"][1]["train_number"])
            if pair in seen_pairs or hub_counts[c["interchange"]] >= 2:
                continue
            seen_pairs.add(pair)
            hub_counts[c["interchange"]] += 1
            c.pop("_sort", None)
            c["rank"] = len(connecting_out) + 1
            connecting_out.append(c)
            if len(connecting_out) >= limit:
                break

        msg = None
        if not direct_out and not connecting_out:
            msg = (
                f"No direct or 1-transfer connecting trains found between {src_name} ({src_code}) and "
                f"{dst_name} ({dst_code}) on {journey_date} within the local timetable ({len(train_repo.timetable):,} trains)."
            )

        return {
            "source": {"code": src_code, "name": src_name},
            "destination": {"code": dst_code, "name": dst_name},
            "journey_date": journey_date,
            "transfer_min": transfer_min,
            "direct_trains": direct_out,
            "connecting_journeys": connecting_out,
            "hubs_evaluated": len(hub_counts),
            "criteria": [
                "1. Connection safety (Transfer Buffer = Connecting Dep - Predicted Incoming Arr - Transfer Time)",
                "2. Lowest probability of missing the connecting train",
                "3. Shortest total journey duration & reasonable transfer waiting time",
                "4. Diversity across intermediate interchange hubs",
            ],
            "coverage_note": (
                f"Searched {len(train_repo.timetable):,} verified Indian Railways trains across "
                f"{len(train_repo.station_trains):,} timetable stations."
            ),
            "message": msg,
        }


discovery_service = DiscoveryService()
