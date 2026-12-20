"""Combines parsed ticket legs (single or multi-ticket), validates against the
verified NTES timetable and station dataset, and builds the editable proposed journey."""
from __future__ import annotations

from typing import Any

from app.services.railway_service import railway_service
from app.services.station_service import station_service


class JourneyExtractionService:
    def build_proposal(self, parsed_docs: list[dict[str, Any]], engine: str) -> dict[str, Any]:
        warnings: list[str] = []
        legs: list[dict[str, Any]] = []
        pnr_masked = None
        j_date = None
        booking_status = None
        travel_class = None
        quota = None

        for doc in parsed_docs:
            pnr_masked = pnr_masked or doc.get("pnr_masked")
            j_date = j_date or doc.get("journey_date")
            booking_status = booking_status or doc.get("booking_status")
            travel_class = travel_class or doc.get("travel_class")
            quota = quota or doc.get("quota")
            legs.extend(doc.get("legs") or [])

        # Enrich and validate each leg against NTES timetable
        for leg in legs:
            tn = leg.get("train_number")
            info = railway_service.get_train(tn) if tn else None
            if info:
                leg["train_name"] = info["train_name"]
                leg["_verified_train"] = True
            else:
                leg["_verified_train"] = False
                if tn:
                    warnings.append(f"Train {tn} was not found in the local NTES timetable; please verify.")

        base_conf = 0.96 if engine == "pymupdf_native" else 0.78
        confidence: dict[str, float] = {}
        field_status: dict[str, str] = {}
        missing_fields: list[str] = []

        leg_a = legs[0] if len(legs) >= 1 else None
        leg_b = legs[1] if len(legs) >= 2 else None

        train_a = leg_a["train_number"] if leg_a else None
        boarding = leg_a["boarding_station_code"] if leg_a else None
        dest_a = leg_a["destination_station_code"] if leg_a else None

        train_b = None
        interchange = None
        destination = dest_a

        if leg_a and leg_b:
            # Verify whether leg_a and leg_b genuinely connect (never assume unrelated tickets connect)
            dest_a_c = leg_a.get("destination_station_code")
            board_b_c = leg_b.get("boarding_station_code")
            if dest_a_c and board_b_c and dest_a_c == board_b_c:
                train_b = leg_b["train_number"]
                interchange = dest_a_c
                destination = leg_b.get("destination_station_code")
            else:
                train_b = leg_b["train_number"]
                interchange = dest_a_c or board_b_c
                destination = leg_b.get("destination_station_code")
                field_status["interchange"] = "conflict"
                warnings.append(
                    f"Two tickets detected, but Leg A destination ({dest_a_c or '?'}) and "
                    f"Leg B boarding ({board_b_c or '?'}) do not match — please verify interchange station."
                )

        def _mark(field: str, val: Any, verified: bool = True) -> None:
            if field in field_status:
                return
            if not val:
                field_status[field] = "missing"
                confidence[field] = 0.0
                missing_fields.append(field)
            elif verified:
                field_status[field] = "extracted" if base_conf >= 0.85 else "uncertain"
                confidence[field] = base_conf
            else:
                field_status[field] = "uncertain"
                confidence[field] = 0.55

        _mark("train_a", train_a, bool(leg_a and leg_a.get("_verified_train")))
        _mark("boarding", boarding, bool(boarding and station_service.get(boarding)))
        _mark("destination", destination, bool(destination and station_service.get(destination)))
        _mark("journey_date", j_date, True)
        if leg_b:
            _mark("train_b", train_b, bool(leg_b.get("_verified_train")))
            _mark("interchange", interchange, bool(interchange and station_service.get(interchange)))
        else:
            field_status["train_b"] = "missing"
            field_status["interchange"] = "missing"
            confidence["train_b"] = 0.0
            confidence["interchange"] = 0.0
            missing_fields.append("connecting_train_number")
            warnings.append(
                "Only one train was detected on the uploaded ticket. You can assess this single train "
                "or enter your connecting Train B and interchange station below."
            )

        # Strip private helper keys
        clean_legs = [{k: v for k, v in leg.items() if not k.startswith("_")} for leg in legs]

        return {
            "extracted_data": {
                "pnr_masked": pnr_masked,
                "journey_date": j_date,
                "booking_status": booking_status,
                "travel_class": travel_class,
                "quota": quota,
                "legs": clean_legs,
            },
            "proposed_journey": {
                "train_a": train_a,
                "train_b": train_b,
                "boarding": boarding,
                "interchange": interchange,
                "destination": destination,
                "journey_date": j_date,
                "transfer_min": 15,
            },
            "confidence": confidence,
            "field_status": field_status,
            "missing_fields": missing_fields,
            "warnings": warnings,
        }


journey_extraction_service = JourneyExtractionService()
