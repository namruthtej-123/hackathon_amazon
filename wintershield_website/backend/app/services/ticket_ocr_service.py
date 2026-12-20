"""OCR and native PDF text extraction for railway tickets.
Uses PyMuPDF (`pymupdf`) for native PDF text first, falling back to Tesseract OCR
for scanned PDFs and image uploads. Returns explicit `ocr_unavailable` when Tesseract
is not installed on the host."""
from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import Any

from app.config import settings

log = logging.getLogger("wintershield.ticket_ocr")

try:
    import pymupdf  # type: ignore
    HAS_PYMUPDF = True
except Exception:  # pragma: no cover
    pymupdf = None
    HAS_PYMUPDF = False

try:
    import pytesseract  # type: ignore
    from PIL import Image, ImageOps  # type: ignore

    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
    HAS_PYTESSERACT_PKG = True
except Exception:  # pragma: no cover
    pytesseract = None
    Image = None
    ImageOps = None
    HAS_PYTESSERACT_PKG = False


def has_tesseract_binary() -> bool:
    if not HAS_PYTESSERACT_PKG:
        return False
    cmd = settings.tesseract_cmd or shutil.which("tesseract")
    if cmd and Path(cmd).exists():
        return True
    # Common Windows install location
    win_default = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if win_default.exists():
        pytesseract.pytesseract.tesseract_cmd = str(win_default)
        return True
    return False


class TicketOCRService:
    def capabilities(self) -> dict[str, bool]:
        return {"pdf_text": HAS_PYMUPDF, "image_ocr": has_tesseract_binary()}

    def _ocr_pil_image(self, img: Any) -> str:
        gray = ImageOps.grayscale(img)
        gray = ImageOps.autocontrast(gray)
        return pytesseract.image_to_string(gray, config="--psm 6")

    def extract_text(self, path: Path, doc_type: str) -> dict[str, Any]:
        """Return `{text, pages, engine, ocr_unavailable, warnings}`."""
        warnings: list[str] = []
        if doc_type == "PDF":
            if not HAS_PYMUPDF:
                return {
                    "text": "",
                    "pages": 0,
                    "engine": "unavailable",
                    "ocr_unavailable": True,
                    "warnings": ["PyMuPDF is not installed on the server; cannot read PDF files."],
                }
            doc = pymupdf.open(path)
            try:
                pages = len(doc)
                texts = [page.get_text("text") or "" for page in doc]
                joined = "\n".join(texts).strip()
                if len(joined) >= 25:
                    return {
                        "text": joined,
                        "pages": pages,
                        "engine": "pymupdf_native",
                        "ocr_unavailable": False,
                        "warnings": warnings,
                    }
                # Scanned PDF — try Tesseract OCR on rendered pages
                if not has_tesseract_binary():
                    return {
                        "text": "",
                        "pages": pages,
                        "engine": "ocr_unavailable",
                        "ocr_unavailable": True,
                        "warnings": [
                            "This PDF appears to be a scanned image and Tesseract OCR is not installed on this machine. "
                            "Please enter journey details manually or install Tesseract OCR."
                        ],
                    }
                ocr_pages = []
                for page in doc:
                    pix = page.get_pixmap(dpi=220)
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    ocr_pages.append(self._ocr_pil_image(img))
                return {
                    "text": "\n".join(ocr_pages).strip(),
                    "pages": pages,
                    "engine": "tesseract_ocr",
                    "ocr_unavailable": False,
                    "warnings": ["Extracted from scanned PDF via OCR; please carefully verify all fields."],
                }
            finally:
                doc.close()

        # Image file (JPG / PNG)
        if not has_tesseract_binary():
            return {
                "text": "",
                "pages": 1,
                "engine": "ocr_unavailable",
                "ocr_unavailable": True,
                "warnings": [
                    "Image OCR requires Tesseract OCR, which is not installed on this machine. "
                    "Native text PDFs are supported automatically, or you can enter your journey manually."
                ],
            }
        with Image.open(path) as img:
            text = self._ocr_pil_image(img)
        return {
            "text": text.strip(),
            "pages": 1,
            "engine": "tesseract_ocr",
            "ocr_unavailable": False,
            "warnings": ["Extracted from ticket image via OCR; please verify every field before confirming."],
        }


ticket_ocr_service = TicketOCRService()
