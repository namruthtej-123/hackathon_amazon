"""Station coordinates from the existing DataMeet stations.json (never invented)."""
from __future__ import annotations

import json
import logging
from typing import Optional

from app.config import settings

log = logging.getLogger("wintershield.stations")


class StationService:
    def __init__(self) -> None:
        self.by_code: dict[str, dict] = {}
        self.loaded = False
        self.error: Optional[str] = None

    def load(self, extra_names: dict[str, str] | None = None) -> None:
        try:
            data = json.loads(settings.stations_json.read_text(encoding="utf-8"))
            for f in data.get("features", []):
                p = f.get("properties") or {}
                g = f.get("geometry") or {}
                code = (p.get("code") or "").strip().upper()
                coords = g.get("coordinates") or []
                if not code or len(coords) < 2 or coords[0] is None or coords[1] is None:
                    continue
                lon, lat = float(coords[0]), float(coords[1])
                if not (6 <= lat <= 38 and 67 <= lon <= 98):
                    continue
                self.by_code[code] = {"code": code, "name": (p.get("name") or code).strip(), "state": p.get("state"),
                                      "zone": p.get("zone"), "lat": lat, "lon": lon}
            # Prefer official NTES names where we have them (coordinates still DataMeet only)
            for code, name in (extra_names or {}).items():
                if code in self.by_code and name:
                    self.by_code[code]["ntes_name"] = name
            self.loaded = True
            log.info("Loaded %d stations with coordinates", len(self.by_code))
        except Exception as e:  # pragma: no cover
            self.error = str(e)
            log.exception("Station dataset unavailable")

    def get(self, code: str | None) -> Optional[dict]:
        return self.by_code.get((code or "").strip().upper())

    def coords(self, code: str | None) -> tuple[float, float] | None:
        s = self.get(code)
        return (s["lat"], s["lon"]) if s else None

    def search(self, q: str, limit: int = 10, timetable_names: dict[str, str] | None = None) -> list[dict]:
        q = (q or "").strip().upper()
        if not q:
            return []
        exact, prefix, contains = [], [], []
        for code, s in self.by_code.items():
            name = (s.get("ntes_name") or s["name"]).upper()
            if code == q:
                exact.append(s)
            elif code.startswith(q) or name.startswith(q):
                prefix.append(s)
            elif q in name:
                contains.append(s)
        out = (exact + sorted(prefix, key=lambda s: len(s["code"])) + contains)[:limit]
        return [{"code": s["code"], "name": (s.get("ntes_name") or s["name"]).title(), "state": s.get("state"),
                 "zone": s.get("zone"), "lat": s["lat"], "lon": s["lon"]} for s in out]


station_service = StationService()
