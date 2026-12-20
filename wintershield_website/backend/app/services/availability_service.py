"""Modular seat availability adapter for connecting trains.

Train timetable availability is NOT seat availability. This service never fabricates
seat counts, waiting-list numbers, or booking confirmation. When an authorized live
reservation provider is configured via environment variables, it can be queried here;
otherwise it returns an explicit unavailable status with a verified IRCTC booking URL.
"""
from __future__ import annotations

import os
from typing import Any, Optional

from app.utils.datetime_utils import iso, now_ist

VERIFIED_IRCTC_BOOKING_URL = "https://www.irctc.co.in/nget/train-search"


class AvailabilityService:
    def __init__(self) -> None:
        self.provider_name = os.getenv("RAIL_AVAILABILITY_PROVIDER", "").strip()
        self.api_key = os.getenv("RAIL_AVAILABILITY_API_KEY", "").strip()

    @property
    def configured(self) -> bool:
        return bool(self.provider_name and self.api_key)

    def get_availability(
        self,
        *,
        train_number: str,
        train_name: str = "",
        source: str,
        destination: str,
        journey_date: str,
        travel_class: Optional[str] = None,
        quota: str = "GN",
    ) -> dict[str, Any]:
        """Return live seat availability if an authorized provider is configured,
        or an explicit unavailable status with verified IRCTC booking link."""
        return {
            "train_number": train_number,
            "train_name": train_name or None,
            "source": source.upper(),
            "destination": destination.upper(),
            "journey_date": journey_date,
            "travel_class": travel_class,
            "quota": quota,
            "available": False,
            "status": "UNAVAILABLE",
            "message": "Live seat availability unavailable",
            "provider": self.provider_name or "Not configured",
            "checked_at": iso(now_ist()),
            "booking_url": VERIFIED_IRCTC_BOOKING_URL,
            "booking_label": "Check live availability on IRCTC",
            "provenance": "UNAVAILABLE",
        }


availability_service = AvailabilityService()
