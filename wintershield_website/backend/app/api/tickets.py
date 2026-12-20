from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.schemas import TicketConfirmRequest, TicketConfirmResponse, TicketExtraction
from app.services.ticket_service import ticket_service

router = APIRouter(prefix="/api/tickets", tags=["Ticket Upload & OCR"])


@router.post("/upload", response_model=TicketExtraction)
async def upload_tickets(files: list[UploadFile] = File(...)):
    try:
        return await ticket_service.process_uploads(files)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ticket processing error: {e}")


@router.post("/confirm", response_model=TicketConfirmResponse)
def confirm_ticket(req: TicketConfirmRequest):
    return ticket_service.confirm_journey(req.model_dump())


@router.get("/{ticket_id}/status")
def ticket_status(ticket_id: str):
    st = ticket_service.get_status(ticket_id)
    if not st:
        raise HTTPException(status_code=404, detail="Ticket extraction record not found.")
    return st
