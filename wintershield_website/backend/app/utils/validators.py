from __future__ import annotations

import re
from datetime import date

TRAIN_RE = re.compile(r"^\d{5}$")
STATION_RE = re.compile(r"^[A-Z]{1,5}$")


def norm_train(n: str | None) -> str | None:
    if n is None:
        return None
    n = str(n).strip()
    return n.zfill(5) if n.isdigit() and len(n) <= 5 else n


def is_train_number(n: str | None) -> bool:
    return bool(n) and bool(TRAIN_RE.match(n))


def norm_station(c: str | None) -> str | None:
    return c.strip().upper() if c else None


def parse_date(s: str) -> date:
    return date.fromisoformat(s)
