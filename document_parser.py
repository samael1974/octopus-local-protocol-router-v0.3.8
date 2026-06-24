"""Parsing di documenti PDF / DOCX / immagini.

Per ogni input restituisce un dict con:
  text, file_type, char_count, extraction_method, ocr_used, error.

Politica: prima estrazione diretta (testo selezionabile); se troppo poco
testo, fallback OCR. Tutto avviene in locale.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ocr import ocr_image, ocr_pdf
from utils import get_logger, load_app_settings

LOG = get_logger()


@dataclass
class ExtractionResult:
    text: str
    file_type: str
    extraction_method: str
    ocr_used: bool
    error: str | None = None

    @property
    def char_count(self) -> int:
        return len(self.text or "")

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "file_type": self.file_type,
            "char_count": self.char_count,
            "extraction_method": self.extraction_method,
            "ocr_used": self.ocr_used,
            "error": self.error,
        }


SUPPORTED_EXT = {".pdf", ".docx", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".txt", ".eml", ".msg"}


def detect_type(path: str | Path) -> str:
    ext = Path(path).suffix.lower()
    return {
        ".pdf": "pdf",
        ".docx": "docx",
        ".png": "image", ".jpg": "image", ".jpeg": "image",
        ".tif": "image", ".tiff": "image",
        ".bmp": "image", ".webp": "image",
        ".txt": "text",
        ".eml": "email", ".msg": "email",
    }.get(ext, "unknown")


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------

def _extract_pdf_text_direct(path: str | Path) -> tuple[str, str]:
    """Estrazione diretta del testo da PDF. Restituisce (testo, metodo)."""
    # Tentativo 1: pdfplumber (qualita' migliore)
    try:
        import pdfplumber  # type: ignore
        chunks = []
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                t = page.extract_text() or ""
                if t:
                    chunks.append(t)
        return "\n".join(chunks).strip(), "pdfplumber"
    except ImportError:
        LOG.warning("pdfplumber non installato, provo pypdf")
    except Exception as e:
        LOG.warning("pdfplumber fallito (%s), provo pypdf", e)

    # Tentativo 2: pypdf
    try:
        from pypdf import PdfReader  # type: ignore
        reader = PdfReader(str(path))
        chunks = [(p.extract_text() or "") for p in reader.pages]
        return "\n".join(chunks).strip(), "pypdf"
    except ImportError:
        return "", "none"
    except Exception as e:
        LOG.exception("pypdf fallito su %s: %s", path, e)
        return "", "none"


def extract_pdf(path: str | Path) -> ExtractionResult:
    settings = load_app_settings().get("ocr", {})
    min_chars = int(settings.get("min_text_chars_for_no_ocr", 200))

    text, method = _extract_pdf_text_direct(path)
    if text and len(text) >= min_chars:
        return ExtractionResult(text=text, file_type="pdf",
                                extraction_method=method, ocr_used=False)

    # Testo troppo scarso: probabile PDF scansionato -> OCR
    LOG.info("Testo PDF estratto = %d caratteri (< %d): tentativo OCR.", len(text), min_chars)
    ocr_r = ocr_pdf(path)
    if ocr_r.text:
        combined = (text + "\n" + ocr_r.text).strip() if text else ocr_r.text
        return ExtractionResult(text=combined, file_type="pdf",
                                extraction_method=f"{method}+ocr" if text else ocr_r.method,
                                ocr_used=True, error=ocr_r.error)
    return ExtractionResult(text=text or "", file_type="pdf",
                            extraction_method=method, ocr_used=False, error=ocr_r.error)


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------

def extract_docx(path: str | Path) -> ExtractionResult:
    try:
        from docx import Document  # type: ignore
    except ImportError:
        return ExtractionResult(text="", file_type="docx", extraction_method="none",
                                ocr_used=False, error="python-docx non installato.")
    try:
        doc = Document(str(path))
        chunks = [p.text for p in doc.paragraphs if p.text]
        # tabelle
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        chunks.append(cell.text)
        return ExtractionResult(text="\n".join(chunks).strip(), file_type="docx",
                                extraction_method="python-docx", ocr_used=False)
    except Exception as e:
        LOG.exception("DOCX fallito %s", path)
        return ExtractionResult(text="", file_type="docx", extraction_method="python-docx",
                                ocr_used=False, error=str(e))


# ---------------------------------------------------------------------------
# Immagini
# ---------------------------------------------------------------------------

def extract_image(path: str | Path) -> ExtractionResult:
    r = ocr_image(path)
    return ExtractionResult(text=r.text, file_type="image",
                            extraction_method=r.method, ocr_used=r.used_ocr, error=r.error)


# ---------------------------------------------------------------------------
# TXT
# ---------------------------------------------------------------------------

def extract_text_file(path: str | Path) -> ExtractionResult:
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace").strip()
        return ExtractionResult(text=text, file_type="text",
                                extraction_method="raw_read", ocr_used=False)
    except Exception as e:
        return ExtractionResult(text="", file_type="text", extraction_method="raw_read",
                                ocr_used=False, error=str(e))


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

def extract(path: str | Path) -> ExtractionResult:
    """Dispatcher generico: sceglie il parser corretto in base all'estensione."""
    p = Path(path)
    if not p.exists():
        return ExtractionResult(text="", file_type="unknown", extraction_method="none",
                                ocr_used=False, error=f"File non trovato: {p}")
    ftype = detect_type(p)
    if ftype == "pdf":
        return extract_pdf(p)
    if ftype == "docx":
        return extract_docx(p)
    if ftype == "image":
        return extract_image(p)
    if ftype == "text":
        return extract_text_file(p)
    if ftype == "email":
        from email_parser import extract_eml
        eml = extract_eml(p)
        return ExtractionResult(text=eml.get("body_plain", ""), file_type="email",
                                extraction_method="eml_parser", ocr_used=False)
    return ExtractionResult(text="", file_type=ftype, extraction_method="none",
                            ocr_used=False, error=f"Formato non supportato: {p.suffix}")
