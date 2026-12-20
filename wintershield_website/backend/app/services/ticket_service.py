"""Secure railway ticket upload, validation, temporary processing, and confirmation."""
from __future__ import annotations

import logging
import uuid
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import UploadFile

from app.config import settings
from app.services.journey_extraction_service import journey_extraction_service
from app.services.railway_service import railway_service
from app.services.ticket_ocr_service import ticket_ocr_service
from app.services.ticket_parser import ticket_parser
from app.utils.datetime_utils import iso, now_ist
from app.utils.validators import is_train_number, norm_station, norm_train

log = logging.getLogger("wintershield.tickets")

ALLOWED_EXTS = {".pdf", ".jpg", ".jpeg", ".png"}
ALLOWED_MIMES = {"application/pdf", "image/jpeg", "image/png", "image/jpg"}


def _detect_type_by_magic(head: bytes, ext: str) -> str | None:
    if head.startswith(b"%PDF"):
        return "PDF"
    if head.startswith(b"\xff\xd8\xff"):
        return "IMAGE"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "IMAGE"
    return None


class TicketService:
    def __init__(self) -> None:
        self._statuses: dict[str, dict[str, Any]] = {}

    def get_status(self, ticket_id: str) -> dict[str, Any] | None:
        return self._statuses.get(ticket_id)

    async def process_uploads(self, files: list[UploadFile]) -> dict[str, Any]:
        if not files or len(files) > 5:
            raise ValueError("Upload between 1 and 5 ticket files (PDF, JPG, or PNG).")

        ticket_id = str(uuid.uuid4())
        max_bytes = settings.max_upload_mb * 1024 * 1024
        parsed_docs: list[dict[str, Any]] = []
        warnings: list[str] = []
        total_pages = 0
        doc_types: set[str] = set()
        engines: set[str] = set()
        ocr_unavail = False

        for uf in files:
            fname = Path(uf.filename or "ticket").name
            ext = Path(fname).suffix.lower()
            if ext not in ALLOWED_EXTS:
                raise ValueError(f"Unsupported file extension '{ext}'. Allowed: PDF, JPG, JPEG, PNG.")
            if uf.content_type and uf.content_type.lower() not in ALLOWED_MIMES and uf.content_type != "application/octet-stream":
                raise ValueError(f"Unsupported MIME type '{uf.content_type}' for '{fname}'.")

            raw = await uf.read()
            if not raw:
                raise ValueError(f"Uploaded file '{fname}' is empty.")
            if len(raw) > max_bytes:
                raise ValueError(f"File '{fname}' exceeds the {settings.max_upload_mb} MB limit.")

            doc_type = _detect_type_by_magic(raw[:16], ext)
            if not doc_type:
                raise ValueError(f"File '{fname}' does not appear to be a valid PDF, JPEG, or PNG document.")
            doc_types.add(doc_type)

            tmp_path = settings.tmp_upload_dir / f"{ticket_id}_{uuid.uuid4().hex}{ext}"
            try:
                tmp_path.write_bytes(raw)
                ocr_res = ticket_ocr_service.extract_text(tmp_path, doc_type)
                total_pages += int(ocr_res.get("pages", 0))
                engines.add(ocr_res.get("engine", "unknown"))
                warnings.extend(ocr_res.get("warnings", []))
                if ocr_res.get("ocr_unavailable"):
                    ocr_unavail = True
                elif ocr_res.get("text"):
                    parsed_docs.append(ticket_parser.parse_document_text(ocr_res["text"]))
                else:
                    warnings.append(f"No readable text was extracted from '{fname}'.")
            finally:
                # Always delete temporary uploaded file immediately after extraction
                tmp_path.unlink(missing_ok=True)

        engine_lbl = ",".join(sorted(engines)) if engines else "unknown"
        doc_lbl = "MIXED" if len(doc_types) > 1 else (next(iter(doc_types)) if doc_types else "UNKNOWN")

        if ocr_unavail and not parsed_docs:
            status = "ocr_unavailable"
            proposal = journey_extraction_service.build_proposal([], engine_lbl)
        elif not parsed_docs:
            status = "extraction_failed"
            proposal = journey_extraction_service.build_proposal([], engine_lbl)
        else:
            status = "extraction_completed"
            proposal = journey_extraction_service.build_proposal(parsed_docs, engine_lbl)

        all_warnings = list(dict.fromkeys(warnings + proposal["warnings"]))
        self._statuses[ticket_id] = {
            "ticket_id": ticket_id,
            "status": status,
            "created_at": iso(now_ist()),
        }
        return {
            "ticket_id": ticket_id,
            "status": status,
            "document_type": doc_lbl,
            "pages": total_pages,
            "ocr_engine": engine_lbl,
            "extracted_data": proposal["extracted_data"],
            "proposed_journey": proposal["proposed_journey"],
            "confidence": proposal["confidence"],
            "field_status": proposal["field_status"],
            "missing_fields": proposal["missing_fields"],
            "warnings": all_warnings,
            "requires_confirmation": True,
        }

    def confirm_journey(self, payload: dict[str, Any]) -> dict[str, Any]:
        errors: list[str] = []
        warnings: list[str] = []

        train_a = norm_train(payload.get("train_a"))
        train_b = norm_train(payload.get("train_b")) if payload.get("train_b") else None
        boarding = norm_station(payload.get("boarding"))
        interchange = norm_station(payload.get("interchange")) if payload.get("interchange") else None
        destination = norm_station(payload.get("destination"))
        j_date = (payload.get("journey_date") or "").strip()
        transfer_min = int(payload.get("transfer_min", settings.default_transfer_min))

        if not train_a or not is_train_number(train_a):
            errors.append("Incoming Train A must be a valid 5-digit Indian Railways train number.")
        if not boarding:
            errors.append("Boarding station code is required.")
        if not destination:
            errors.append("Destination station code is required.")
        if not j_date:
            errors.append("Journey date (YYYY-MM-DD) is required.")
        else:
            try:
                date.fromisoformat(j_date)
            except ValueError:
                errors.append("Journey date must be in YYYY-MM-DD format.")

        if train_b and not is_train_number(train_b):
            errors.append("Connecting Train B must be a valid 5-digit train number.")
        if train_b and not interchange:
            errors.append("Interchange station code is required when specifying Connecting Train B.")

        # Validate routes against verified NTES timetable
        if train_a and not errors:
            ra = railway_service.get_route(train_a, include_geometry=False)
            if not ra:
                errors.append(f"Train A ({train_a}) was not found in the local NTES timetable dataset.")
            else:
                codes_a = [s["code"] for s in ra["stops"]]
                alight_a = interchange if train_b else destination
                if boarding not in codes_a:
                    errors.append(f"Boarding station {boarding} is not on Train {train_a}'s route.")
                if alight_a and alight_a not in codes_a:
                    errors.append(f"Station {alight_a} is not on Train {train_a}'s route.")
                elif boarding in codes_a and alight_a in codes_a and codes_a.index(alight_a) <= codes_a.index(boarding):
                    errors.append(f"Station {alight_a} does not follow {boarding} on Train {train_a}.")

        if train_b and interchange and not errors:
            rb = railway_service.get_route(train_b, include_geometry=False)
            if not rb:
                errors.append(f"Train B ({train_b}) was not found in the local NTES timetable dataset.")
            else:
                codes_b = [s["code"] for s in rb["stops"]]
                if interchange not in codes_b:
                    errors.append(f"Interchange station {interchange} is not on Train {train_b}'s route.")
                if destination not in codes_b:
                    errors.append(f"Destination station {destination} is not on Train {train_b}'s route.")
                elif interchange in codes_b and destination in codes_b and codes_b.index(destination) <= codes_b.index(interchange):
                    errors.append(f"Destination {destination} does not follow {interchange} on Train {train_b}.")

        if errors:
            return {"valid": False, "errors": errors, "warnings": warnings, "journey_request": None}

        return {
            "valid": True,
            "errors": [],
            "warnings": warnings,
            "journey_request": {
                "train_a": train_a,
                "train_b": train_b,
                "boarding": boarding,
                "interchange": interchange,
                "destination": destination,
                "journey_date": j_date,
                "transfer_min": transfer_min,
            },
        }


ticket_service = TicketService()
