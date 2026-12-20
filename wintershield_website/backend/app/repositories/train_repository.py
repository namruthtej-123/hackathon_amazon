"""Read-only repository over derived NTES timetables, historical stats, and Parquet runs."""
from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import date
from typing import Any, Optional

import pyarrow.compute as pc
import pyarrow.parquet as pq

from app.config import settings
from app.utils.datetime_utils import epoch_ms_to_ist, iso

log = logging.getLogger("wintershield.train_repo")


class TrainRepository:
    def __init__(self) -> None:
        self.timetable: dict[str, dict[str, Any]] = {}
        self.train_meta: dict[str, dict[str, Any]] = {}
        self.history_stats: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.station_trains: dict[str, list[tuple[str, int]]] = defaultdict(list)
        self.station_names: dict[str, str] = {}
        self.scenarios_data: dict[str, Any] = {"sample_journeys": [], "scenarios": []}
        self.timetable_loaded = False
        self.history_loaded = False

    def load(self) -> None:
        tt_path = settings.derived_dir / "timetable.json"
        if tt_path.exists():
            self.timetable = json.loads(tt_path.read_text(encoding="utf-8"))
            self.station_trains.clear()
            self.station_names.clear()
            for tn, t in self.timetable.items():
                for idx, st in enumerate(t.get("stops", [])):
                    code = st["code"]
                    self.station_trains[code].append((tn, idx))
                    if st.get("name") and code not in self.station_names:
                        self.station_names[code] = st["name"]
            self.timetable_loaded = True
            log.info("Loaded timetable index: %d trains", len(self.timetable))

        meta_path = settings.derived_dir / "train_meta.json"
        if meta_path.exists():
            self.train_meta = json.loads(meta_path.read_text(encoding="utf-8"))
            log.info("Loaded train metadata: %d trains", len(self.train_meta))

        hist_path = settings.derived_dir / "train_history.parquet"
        if hist_path.exists():
            tbl = pq.read_table(hist_path)
            self.history_stats.clear()
            for row in tbl.to_pylist():
                self.history_stats[str(row["train_number"])].append(
                    {
                        "code": row["station_code"],
                        "runs": int(row["runs"]),
                        "mean_arrival_delay_min": round(float(row["mean"]), 1),
                        "median_arrival_delay_min": round(float(row["median"]), 1),
                        "p90_arrival_delay_min": round(float(row["p90"]), 1),
                    }
                )
            self.history_loaded = True
            log.info("Loaded historical stats for %d trains", len(self.history_stats))

        scen_path = settings.derived_dir / "scenarios.json"
        if scen_path.exists():
            self.scenarios_data = json.loads(scen_path.read_text(encoding="utf-8"))
            log.info(
                "Loaded %d live samples, %d replay scenarios",
                len(self.scenarios_data.get("sample_journeys", [])),
                len(self.scenarios_data.get("scenarios", [])),
            )

    def get_timetable(self, train_number: str) -> Optional[dict[str, Any]]:
        return self.timetable.get(train_number)

    def get_meta(self, train_number: str) -> Optional[dict[str, Any]]:
        return self.train_meta.get(train_number)

    def get_history_stats(self, train_number: str) -> list[dict[str, Any]]:
        return self.history_stats.get(train_number, [])

    def get_historical_run(self, train_number: str, start_date_iso: str) -> list[dict[str, Any]]:
        """Filtered PyArrow read of a single (train_number, start_date) run from the parent cleaned Parquet."""
        if not settings.history_parquet.exists():
            return []
        sd = date.fromisoformat(start_date_iso)
        cols = [
            "train_number",
            "start_date",
            "seq",
            "station_code",
            "scheduled_arrival",
            "scheduled_departure",
            "actual_arrival",
            "actual_departure",
            "arrival_delay_min",
            "departure_delay_min",
        ]
        try:
            tbl = pq.read_table(
                settings.history_parquet,
                columns=cols,
                filters=[("train_number", "=", train_number), ("start_date", "=", sd)],
            )
        except Exception as e:
            log.warning("Filtered parquet read failed for %s/%s: %s", train_number, start_date_iso, e)
            return []
        if tbl.num_rows == 0:
            return []
        # Cast timestamp columns to int64 ms to avoid Python 3.14 pandas tz issues
        rows = []
        seqs = tbl.column("seq").to_pylist()
        codes = tbl.column("station_code").cast("string").to_pylist()
        sa = pc.cast(tbl.column("scheduled_arrival"), "int64").to_pylist()
        sd_col = pc.cast(tbl.column("scheduled_departure"), "int64").to_pylist()
        aa = pc.cast(tbl.column("actual_arrival"), "int64").to_pylist()
        ad = pc.cast(tbl.column("actual_departure"), "int64").to_pylist()
        adel = tbl.column("arrival_delay_min").to_pylist()
        ddel = tbl.column("departure_delay_min").to_pylist()
        for i in range(tbl.num_rows):
            rows.append(
                {
                    "seq": int(seqs[i]),
                    "code": str(codes[i]).strip().upper(),
                    "scheduled_arrival": iso(epoch_ms_to_ist(sa[i])),
                    "scheduled_departure": iso(epoch_ms_to_ist(sd_col[i])),
                    "actual_arrival": iso(epoch_ms_to_ist(aa[i])),
                    "actual_departure": iso(epoch_ms_to_ist(ad[i])),
                    "arrival_delay_min": float(adel[i]) if adel[i] is not None else None,
                    "departure_delay_min": float(ddel[i]) if ddel[i] is not None else None,
                }
            )
        rows.sort(key=lambda r: r["seq"])
        return rows


train_repo = TrainRepository()
