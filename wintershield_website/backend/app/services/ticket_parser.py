"""Regex & heuristic parser for Indian Railways e-tickets (IRCTC PDF / PRS / screenshots).
Privacy rule: masks PNR (keeps last 4 digits only) and never extracts or returns passenger
names, phone numbers, addresses, or ID numbers."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Optional

from app.repositories.train_repository import train_repo
from app.services.station_service import station_service

PNR_RE = re.compile(r"\bPNR(?:\s*NO\.?|\s*NUMBER)?\s*[:\-]?\s*(\d{3}[\s\-]?\d{3}[\s\-]?\d{4}|\d{10})\b", re.I)
TRAIN_LABELED_RE = re.compile(
    r"(?:TRAIN\s*(?:NO\.?|NUMBER|NAME)?\s*[:\-/]?\s*)(\d{5})\s*[/\-]?\s*([A-Z][A-Z0-9\s\-]{2,32})?",
    re.I,
)
FIVE_DIGIT_RE = re.compile(r"\b([012]\d{4})\b")
DATE_DMY_NUM_RE = re.compile(r"\b(\d{1,2})[\-/](\d{1,2})[\-/](20\d{2})\b")
DATE_DMY_MON_RE = re.compile(
    r"\b(\d{1,2})[\-\s](Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\-\s,]+(20\d{2})\b",
    re.I,
)
DATE_YMD_RE = re.compile(r"\b(20\d{2})[\-/](\d{1,2})[\-/](\d{1,2})\b")
STATION_PAREN_RE = re.compile(r"([A-Z][A-Z\s\.]{2,30}?)\s*\(([A-Z]{2,5})\)")
FROM_TO_RE = re.compile(
    r"(?:FROM|BOARDING(?:\s*AT)?)\s*[:\-]?\s*([A-Z][A-Z\s\.]{1,28}?)(?:\(([A-Z]{2,5})\))?(?:\s+(?:TO|DEST)|$|\n)",
    re.I,
)
TO_RE = re.compile(
    r"(?:TO|DESTINATION|UPTO)\s*[:\-]?\s*([A-Z][A-Z\s\.]{1,28}?)(?:\(([A-Z]{2,5})\))?(?:\s|$|\n)",
    re.I,
)
CLASS_RE = re.compile(r"\b(1A|2A|3A|3E|SL|CC|EC|2S|FC)\b")
QUOTA_RE = re.compile(r"\b(GN|TQ|PT|LD|SS|HO|DF|PH|GENERAL|TATKAL)\b", re.I)
STATUS_RE = re.compile(r"\b(CNF|CONFIRMED|RAC|WL\d+|RLWL\d+|PQWL\d+|GNWL\d+)\b", re.I)
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")


def _mask_pnr(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    return ("X" * max(0, len(digits) - 4)) + digits[-4:] if len(digits) >= 4 else "XXXX"


def _parse_date(text: str) -> Optional[str]:
    for m in DATE_DMY_MON_RE.finditer(text):
        try:
            dt = datetime.strptime(f"{m.group(1)}-{m.group(2)[:3]}-{m.group(3)}", "%d-%b-%Y")
            return dt.date().isoformat()
        except ValueError:
            pass
    for m in DATE_YMD_RE.finditer(text):
        try:
            dt = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            return dt.date().isoformat()
        except ValueError:
            pass
    for m in DATE_DMY_NUM_RE.finditer(text):
        try:
            dt = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            return dt.date().isoformat()
        except ValueError:
            pass
    return None


def _lookup_station_code(name_or_code: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    if not name_or_code:
        return None, None
    s = name_or_code.strip().upper()
    if station_service.get(s) or s in train_repo.station_names:
        return s, train_repo.station_names.get(s) or (station_service.get(s) or {}).get("name")
    # Search by name
    hits = station_service.search(s, limit=1)
    if hits:
        return hits[0]["code"], hits[0]["name"]
    return None, name_or_code.strip()


class TicketParser:
    def parse_document_text(self, text: str) -> dict[str, Any]:
        """Extract non-PII journey fields from a single ticket document's raw text."""
        pnr_m = PNR_RE.search(text)
        pnr_masked = _mask_pnr(pnr_m.group(1)) if pnr_m else None

        j_date = _parse_date(text)
        cls_m = CLASS_RE.search(text)
        quota_m = QUOTA_RE.search(text)
        status_m = STATUS_RE.search(text)

        # Find train numbers (prefer labeled, then any 5-digit number known in timetable)
        trains: list[tuple[str, Optional[str]]] = []
        seen_t = set()
        for m in TRAIN_LABELED_RE.finditer(text):
            tn = m.group(1)
            tname = m.group(2).strip() if m.group(2) else None
            if tn not in seen_t:
                trains.append((tn, tname))
                seen_t.add(tn)
        if not trains:
            for m in FIVE_DIGIT_RE.finditer(text):
                tn = m.group(1)
                if tn not in seen_t and (train_repo.get_timetable(tn) or train_repo.get_meta(tn)):
                    trains.append((tn, None))
                    seen_t.add(tn)

        # Find station codes in parentheses like "HYDERABAD DECAN (HYB)"
        paren_stations: list[tuple[str, str]] = []
        for m in STATION_PAREN_RE.finditer(text):
            name_raw, code = m.group(1).strip(), m.group(2).strip().upper()
            if station_service.get(code) or code in train_repo.station_names:
                paren_stations.append((code, name_raw))

        board_code, board_name = None, None
        dest_code, dest_name = None, None
        if len(paren_stations) >= 2:
            board_code, board_name = paren_stations[0]
            dest_code, dest_name = paren_stations[1]
        else:
            fm = FROM_TO_RE.search(text)
            if fm:
                board_code, board_name = _lookup_station_code(fm.group(2) or fm.group(1))
            tm = TO_RE.search(text)
            if tm:
                dest_code, dest_name = _lookup_station_code(tm.group(2) or tm.group(1))

        times = [m.group(0) for m in TIME_RE.finditer(text)]
        sched_dep = times[0] if len(times) >= 1 else None
        sched_arr = times[1] if len(times) >= 2 else None

        legs = []
        for idx, (tn, tname) in enumerate(trains[:2]):
            leg_b_code = board_code if idx == 0 else (paren_stations[2][0] if len(paren_stations) >= 4 else None)
            leg_b_name = board_name if idx == 0 else (paren_stations[2][1] if len(paren_stations) >= 4 else None)
            leg_d_code = dest_code if idx == 0 else (paren_stations[3][0] if len(paren_stations) >= 4 else None)
            leg_d_name = dest_name if idx == 0 else (paren_stations[3][1] if len(paren_stations) >= 4 else None)
            legs.append(
                {
                    "train_number": tn,
                    "train_name": tname,
                    "boarding_station_code": leg_b_code,
                    "boarding_station": leg_b_name,
                    "destination_station_code": leg_d_code,
                    "destination_station": leg_d_name,
                    "scheduled_departure": sched_dep if idx == 0 else None,
                    "scheduled_arrival": sched_arr if idx == 0 else None,
                }
            )

        return {
            "pnr_masked": pnr_masked,
            "journey_date": j_date,
            "booking_status": status_m.group(1).upper() if status_m else None,
            "travel_class": cls_m.group(1).upper() if cls_m else None,
            "quota": quota_m.group(1).upper() if quota_m else None,
            "legs": legs,
        }


ticket_parser = TicketParser()
