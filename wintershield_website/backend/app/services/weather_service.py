"""Open-Meteo weather integration (Forecast + Archive) with SQLite caching.
Never fabricates weather: returns explicit UNKNOWN when Open-Meteo is unreachable."""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
from datetime import date, datetime, timedelta
from typing import Any, Optional

import httpx

from app.config import settings
from app.utils.datetime_utils import IST, iso, parse_iso

log = logging.getLogger("wintershield.weather")

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
HOURLY_VARS = (
    "temperature_2m,relative_humidity_2m,dew_point_2m,"
    "surface_pressure,wind_speed_10m,visibility,precipitation,weather_code"
)
ARCHIVE_VARS = (
    "temperature_2m,relative_humidity_2m,dew_point_2m,"
    "surface_pressure,wind_speed_10m,precipitation,weather_code"
)


def calc_fog_risk(
    hum: Optional[float],
    temp: Optional[float],
    dew: Optional[float],
    wind: Optional[float],
    vis_m: Optional[float],
    wcode: Optional[int],
) -> str:
    """Transparent rule-based fog classification matching the training pipeline."""
    if wcode in (45, 48):
        return "HIGH"
    if vis_m is not None:
        if vis_m <= 200:
            return "HIGH"
        if vis_m <= 1000:
            return "MEDIUM"
    if hum is None or temp is None or dew is None:
        return "UNKNOWN"
    dd = temp - dew
    if hum >= 95.0 and dd <= 1.0:
        return "HIGH"
    if hum >= 90.0 and dd <= 2.0:
        return "MEDIUM"
    if hum >= 85.0 and dd <= 2.5 and (wind is None or wind <= 5.0):
        return "MEDIUM"
    return "LOW"


class WeatherService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.last_reachable: Optional[bool] = None
        self._init_cache()

    def _init_cache(self) -> None:
        with sqlite3.connect(settings.weather_cache_db) as con:
            con.execute(
                """CREATE TABLE IF NOT EXISTS weather_day_cache (
                    grid_lat REAL, grid_lon REAL, day TEXT, kind TEXT,
                    fetched_at TEXT, payload TEXT,
                    PRIMARY KEY (grid_lat, grid_lon, day, kind)
                )"""
            )

    @staticmethod
    def _snap(val: float, deg: float = 0.25) -> float:
        return round(round(val / deg) * deg, 2)

    def _cache_get(self, glat: float, glon: float, day: str, kind: str) -> Optional[dict[str, Any]]:
        with self._lock, sqlite3.connect(settings.weather_cache_db) as con:
            row = con.execute(
                "SELECT fetched_at, payload FROM weather_day_cache WHERE grid_lat=? AND grid_lon=? AND day=? AND kind=?",
                (glat, glon, day, kind),
            ).fetchone()
        if not row:
            return None
        fetched_at, payload = row
        # Refresh forecast entries older than 3 hours; historical archive is immutable
        if kind == "forecast":
            try:
                age_h = (datetime.utcnow() - datetime.fromisoformat(fetched_at)).total_seconds() / 3600.0
                if age_h > 3.0:
                    return None
            except Exception:
                pass
        return json.loads(payload)

    def _cache_put(self, glat: float, glon: float, day: str, kind: str, payload: dict[str, Any]) -> None:
        with self._lock, sqlite3.connect(settings.weather_cache_db) as con:
            con.execute(
                "INSERT OR REPLACE INTO weather_day_cache VALUES (?,?,?,?,?,?)",
                (glat, glon, day, kind, datetime.utcnow().isoformat(), json.dumps(payload)),
            )

    def _fetch_batch(
        self, coords: list[tuple[float, float]], day: str, kind: str
    ) -> dict[tuple[float, float], dict[str, Any]]:
        if not coords:
            return {}
        url = FORECAST_URL if kind == "forecast" else ARCHIVE_URL
        params = {
            "latitude": ",".join(f"{c[0]:.2f}" for c in coords),
            "longitude": ",".join(f"{c[1]:.2f}" for c in coords),
            "start_date": day,
            "end_date": day,
            "hourly": HOURLY_VARS if kind == "forecast" else ARCHIVE_VARS,
            "timezone": "Asia/Kolkata",
        }
        out: dict[tuple[float, float], dict[str, Any]] = {}
        try:
            with httpx.Client(timeout=settings.weather_timeout_s) as client:
                r = client.get(url, params=params)
                r.raise_for_status()
                data = r.json()
            self.last_reachable = True
            items = data if isinstance(data, list) else [data]
            for coord, item in zip(coords, items):
                hourly = item.get("hourly") or {}
                if hourly.get("time"):
                    self._cache_put(coord[0], coord[1], day, kind, hourly)
                    out[coord] = hourly
        except Exception as e:
            self.last_reachable = False
            log.warning("Open-Meteo %s fetch failed for %s (%d locs): %s", kind, day, len(coords), e)
        return out

    def get_points_weather(self, points: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Retrieve hourly weather for a list of `{lat, lon, time}` dicts (batched & cached)."""
        today = date.today()
        requests_by_day_kind: dict[tuple[str, str], set[tuple[float, float]]] = {}
        parsed: list[tuple[dict[str, Any], Optional[datetime], float, float, str, str, str]] = []
        cached_map: dict[tuple[float, float, str, str], tuple[dict[str, Any], bool]] = {}

        for p in points:
            lat, lon = float(p["lat"]), float(p["lon"])
            glat, glon = self._snap(lat), self._snap(lon)
            try:
                dt = parse_iso(p["time"]) if isinstance(p["time"], str) else p["time"].astimezone(IST)
            except Exception:
                dt = None
            if dt is None:
                parsed.append((p, None, glat, glon, "", "", ""))
                continue
            rounded = (dt + timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)
            day = rounded.strftime("%Y-%m-%d")
            hour_key = rounded.strftime("%Y-%m-%dT%H:00")
            # Open-Meteo Forecast covers ~today-2..today+15; older dates use Archive
            kind = "archive" if rounded.date() < (today - timedelta(days=2)) else "forecast"
            parsed.append((p, dt, glat, glon, day, hour_key, kind))
            ck = (glat, glon, day, kind)
            if ck not in cached_map:
                hit = self._cache_get(glat, glon, day, kind)
                if hit is not None:
                    cached_map[ck] = (hit, True)
                else:
                    requests_by_day_kind.setdefault((day, kind), set()).add((glat, glon))

        # Batch fetch uncached coordinates (chunks of 25 per Open-Meteo request)
        for (day, kind), coord_set in requests_by_day_kind.items():
            coord_list = sorted(coord_set)
            for i in range(0, len(coord_list), 25):
                fetched = self._fetch_batch(coord_list[i : i + 25], day, kind)
                for c, hourly in fetched.items():
                    cached_map[(c[0], c[1], day, kind)] = (hourly, False)

        results: list[dict[str, Any]] = []
        for p, dt, glat, glon, day, hour_key, kind in parsed:
            base = {
                "lat": float(p["lat"]),
                "lon": float(p["lon"]),
                "time": iso(dt) if dt else p.get("time"),
                "temperature": None,
                "humidity": None,
                "dew_point": None,
                "pressure": None,
                "wind_speed": None,
                "visibility_m": None,
                "precipitation": None,
                "weather_code": None,
                "dew_depression": None,
                "fog_risk": "UNKNOWN",
                "source": "UNAVAILABLE",
            }
            hit = cached_map.get((glat, glon, day, kind))
            if not hit or not hour_key:
                results.append(base)
                continue
            hourly, was_cached = hit
            times = hourly.get("time") or []
            if hour_key not in times:
                results.append(base)
                continue
            idx = times.index(hour_key)

            def _val(key: str) -> Optional[float]:
                arr = hourly.get(key)
                if not arr or idx >= len(arr) or arr[idx] is None:
                    return None
                return float(arr[idx])

            temp = _val("temperature_2m")
            hum = _val("relative_humidity_2m")
            dew = _val("dew_point_2m")
            pres = _val("surface_pressure")
            wind = _val("wind_speed_10m")
            vis = _val("visibility")
            prec = _val("precipitation")
            wcode_f = _val("weather_code")
            wcode = int(wcode_f) if wcode_f is not None else None
            dd = round(temp - dew, 2) if (temp is not None and dew is not None) else None
            risk = calc_fog_risk(hum, temp, dew, wind, vis, wcode)
            src = (
                "CACHED"
                if was_cached
                else ("OPEN-METEO FORECAST" if kind == "forecast" else "OPEN-METEO HISTORICAL")
            )
            base.update(
                {
                    "temperature": round(temp, 1) if temp is not None else None,
                    "humidity": round(hum, 1) if hum is not None else None,
                    "dew_point": round(dew, 1) if dew is not None else None,
                    "pressure": round(pres, 1) if pres is not None else None,
                    "wind_speed": round(wind, 1) if wind is not None else None,
                    "visibility_m": round(vis, 0) if vis is not None else None,
                    "precipitation": round(prec, 2) if prec is not None else None,
                    "weather_code": wcode,
                    "dew_depression": dd,
                    "fog_risk": risk,
                    "source": src,
                }
            )
            results.append(base)
        return results

    @staticmethod
    def aggregate_segment_weather(pts: list[dict[str, Any]]) -> dict[str, Any]:
        """Aggregate point-level weather along a segment to match the exact ML features."""
        valid = [p for p in pts if p.get("temperature") is not None]
        if not valid:
            return {"available": False, "fog_risk": "UNKNOWN", "source": "UNAVAILABLE"}

        def _vals(k: str) -> list[float]:
            return [float(p[k]) for p in valid if p.get(k) is not None]

        temps = _vals("temperature")
        hums = _vals("humidity")
        dews = _vals("dew_point")
        dds = _vals("dew_depression")
        press = _vals("pressure")
        winds = _vals("wind_speed")
        vis = _vals("visibility_m")
        highs = sum(1 for p in valid if p.get("fog_risk") == "HIGH")
        meds = sum(1 for p in valid if p.get("fog_risk") == "MEDIUM")
        n = len(valid)
        fog_risk = "HIGH" if highs > 0 else ("MEDIUM" if meds > 0 else "LOW")
        sources = {p.get("source") for p in valid}
        src = (
            "OPEN-METEO FORECAST"
            if "OPEN-METEO FORECAST" in sources
            else ("OPEN-METEO HISTORICAL" if "OPEN-METEO HISTORICAL" in sources else "CACHED")
        )
        return {
            "available": True,
            "temp_mean": sum(temps) / len(temps),
            "temp_min": min(temps),
            "humidity_mean": sum(hums) / len(hums) if hums else None,
            "humidity_max": max(hums) if hums else None,
            "dew_point_mean": sum(dews) / len(dews) if dews else None,
            "dew_depression_min": min(dds) if dds else None,
            "dew_depression_mean": sum(dds) / len(dds) if dds else None,
            "pressure_mean": sum(press) / len(press) if press else None,
            "wind_speed_mean": sum(winds) / len(winds) if winds else None,
            "wind_speed_min": min(winds) if winds else None,
            "visibility_min_m": min(vis) if vis else None,
            "fog_high_pct": highs / n,
            "fog_med_high_pct": (highs + meds) / n,
            "has_high_fog": 1.0 if highs > 0 else 0.0,
            "fog_risk": fog_risk,
            "source": src,
        }


weather_service = WeatherService()
