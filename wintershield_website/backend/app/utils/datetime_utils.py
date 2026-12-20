"""Timezone-safe helpers. Uses only stdlib datetime with a fixed IST offset
(avoids pandas tz paths that crash on Python 3.14 + pandas 2.2)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def now_ist() -> datetime:
    return datetime.now(IST)


def iso(dt: datetime | None) -> str | None:
    return dt.astimezone(IST).isoformat(timespec="minutes") if dt else None


def parse_hhmm(s: str | None) -> time | None:
    if not s or ":" not in s:
        return None
    try:
        h, m = s.strip().split(":")[:2]
        return time(int(h), int(m))
    except ValueError:
        return None


def combine(start_date: date, day: int, hhmm: str | None) -> datetime | None:
    """Timetable 'Day N HH:MM' relative to the train's start date -> aware IST datetime."""
    t = parse_hhmm(hhmm)
    if t is None:
        return None
    return datetime.combine(start_date + timedelta(days=max(int(day or 1), 1) - 1), t, IST)


def parse_iso(s: str) -> datetime:
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return dt.replace(tzinfo=IST) if dt.tzinfo is None else dt.astimezone(IST)


def minutes_between(a: datetime, b: datetime) -> float:
    return (b - a).total_seconds() / 60.0


def epoch_ms_to_ist(ms: int | None) -> datetime | None:
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1000.0, IST)
