"""Track-routed GPS geometry service reusing the precomputed OSM-routed polylines
from the existing GPS estimation pipeline (never represented as live GPS)."""
from __future__ import annotations

import json
import logging
from typing import Any, Optional

import pyarrow.parquet as pq

from app.config import settings
from app.services.station_service import station_service
from app.utils.calculations import great_circle_points, polyline_point_at

log = logging.getLogger("wintershield.gps")


class GPSService:
    def __init__(self) -> None:
        self.segments: dict[tuple[str, str], tuple[str, list[list[float]]]] = {}
        self.loaded = False

    def load(self) -> None:
        p = settings.derived_dir / "segment_geometry.parquet"
        if not p.exists():
            log.warning("Derived segment geometry not found at %s; using great-circle fallback", p)
            return
        tbl = pq.read_table(p)
        self.segments.clear()
        for row in tbl.to_pylist():
            try:
                pts = json.loads(row["points"])
                if pts and len(pts) >= 2:
                    self.segments[(row["from"], row["to"])] = (row["method"], pts)
            except Exception:
                continue
        self.loaded = True
        log.info("Loaded %d GPS-estimated track segments", len(self.segments))

    def get_segment(self, from_code: str, to_code: str) -> dict[str, Any]:
        c1, c2 = from_code.upper(), to_code.upper()
        hit = self.segments.get((c1, c2))
        if hit:
            return {"from": c1, "to": c2, "points": hit[1], "method": hit[0], "provenance": "GPS-ESTIMATED"}
        rev = self.segments.get((c2, c1))
        if rev:
            return {"from": c1, "to": c2, "points": list(reversed(rev[1])), "method": rev[0], "provenance": "GPS-ESTIMATED"}
        p1 = station_service.coords(c1)
        p2 = station_service.coords(c2)
        if p1 and p2:
            return {
                "from": c1,
                "to": c2,
                "points": great_circle_points(p1[0], p1[1], p2[0], p2[1], n=10),
                "method": "great_circle",
                "provenance": "GPS-ESTIMATED",
            }
        return {"from": c1, "to": c2, "points": [], "method": "unavailable", "provenance": "UNAVAILABLE"}

    def route_geometry(self, station_codes: list[str]) -> list[dict[str, Any]]:
        segs = []
        for i in range(len(station_codes) - 1):
            segs.append(self.get_segment(station_codes[i], station_codes[i + 1]))
        return segs

    def sample_segment_points(
        self, from_code: str, to_code: str, duration_min: float, interval_min: int = 20
    ) -> tuple[str, list[dict[str, Any]]]:
        """Return 20-minute GPS-ESTIMATED coordinates along a segment from departure to arrival."""
        seg = self.get_segment(from_code, to_code)
        pts = seg["points"]
        if not pts:
            return seg["method"], []
        dur = max(float(duration_min), 1.0)
        elapseds: list[float] = []
        t = 0.0
        while t < dur:
            elapseds.append(t)
            t += interval_min
        if not elapseds or abs(elapseds[-1] - dur) > 1e-3:
            elapseds.append(dur)
        out = []
        for el in elapseds:
            lat, lon = polyline_point_at(pts, el / dur)
            out.append({"lat": round(lat, 5), "lon": round(lon, 5), "elapsed_min": round(el, 1)})
        return seg["method"], out


gps_service = GPSService()
