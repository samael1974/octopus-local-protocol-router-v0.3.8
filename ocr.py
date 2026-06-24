"""OCR locale — motori: Tesseract (priorità) o EasyOCR (fallback pure-Python).

Strategia:
  1. Tesseract disponibile nel PATH (o configurato in app_settings.json)
     → usa pytesseract + pre-processing Pillow.
  2. Tesseract non trovato → prova EasyOCR (pip install easyocr).
  3. Nessuno disponibile → degrada a testo vuoto + flag.

Installazione rapida:
  - Tesseract (consigliato per velocità):
      https://github.com/UB-Mannheim/tesseract/wiki  (installer Windows)
      Poi aggiungere il percorso in app_settings.json: ocr.tesseract_cmd
  - EasyOCR (nessun binario, pure Python):
      pip install easyocr
      Al primo avvio scarica i modelli (~500 MB per it+en).

Configurazione in config/app_settings.json:
  "ocr": {
    "enabled": true,
    "engine": "auto",          // "auto" | "tesseract" | "easyocr"
    "lang": "ita+eng",         // Tesseract
    "easyocr_langs": ["it","en"],
    "ocr_dpi": 300,
    "ocr_enhance_scans": true,
    "tesseract_psm": 6,
    "tesseract_cmd": "",       // es. "C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
    "min_text_chars_for_no_ocr": 200
  }
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from utils import get_logger, load_app_settings

LOG = get_logger()

# ── lazy imports ──────────────────────────────────────────────────────────────
_pytesseract = None
_easyocr     = None
_Image = _ImageEnhance = _ImageFilter = None


def _try_pillow():
    global _Image, _ImageEnhance, _ImageFilter
    if _Image is not None:
        return True
    try:
        from PIL import Image, ImageEnhance, ImageFilter
        _Image = Image; _ImageEnhance = ImageEnhance; _ImageFilter = ImageFilter
        return True
    except ImportError:
        return False


def _try_pytesseract():
    global _pytesseract
    if _pytesseract is not None:
        return _pytesseract
    try:
        import pytesseract
        _pytesseract = pytesseract
        return pytesseract
    except ImportError:
        return None


def _try_easyocr():
    global _easyocr
    if _easyocr is not None:
        return _easyocr
    try:
        import easyocr  # type: ignore
        _easyocr = easyocr
        return easyocr
    except ImportError:
        return None


# ── availability checks ───────────────────────────────────────────────────────

def is_tesseract_available() -> bool:
    settings = load_app_settings().get("ocr", {})
    custom = (settings.get("tesseract_cmd") or "").strip()
    if custom:
        return Path(custom).exists()
    return shutil.which("tesseract") is not None


def is_easyocr_available() -> bool:
    return _try_easyocr() is not None


def is_ocr_available() -> bool:
    """True se almeno un motore OCR è disponibile."""
    settings = load_app_settings().get("ocr", {})
    engine = settings.get("engine", "auto")
    if engine == "tesseract":
        return is_tesseract_available()
    if engine == "easyocr":
        return is_easyocr_available()
    # auto
    return is_tesseract_available() or is_easyocr_available()


def ocr_engine_name() -> str:
    """Ritorna il nome del motore OCR attivo ('tesseract', 'easyocr', 'none')."""
    settings = load_app_settings().get("ocr", {})
    engine = settings.get("engine", "auto")
    if engine == "tesseract":
        return "tesseract" if is_tesseract_available() else "none"
    if engine == "easyocr":
        return "easyocr" if is_easyocr_available() else "none"
    if is_tesseract_available():
        return "tesseract"
    if is_easyocr_available():
        return "easyocr"
    return "none"


# ── pre-processing ────────────────────────────────────────────────────────────

def _preprocess(img):
    """Grayscale → contrast boost → binarizzazione → denoise."""
    settings = load_app_settings().get("ocr", {})
    if not settings.get("ocr_enhance_scans", True):
        return img
    if not _try_pillow():
        return img
    try:
        img = img.convert("L")
        if _ImageEnhance:
            img = _ImageEnhance.Contrast(img).enhance(1.8)
        if _Image:
            mean_lum = sum(img.getdata()) / (img.width * img.height)
            threshold = int(mean_lum * 0.85)
            img = img.point(lambda p: 255 if p > threshold else 0, "L")
        if _ImageFilter:
            img = img.filter(_ImageFilter.MedianFilter(size=3))
    except Exception as e:
        LOG.warning("Pre-processing OCR fallito (%s): uso originale", e)
    return img


# ── Tesseract engine ──────────────────────────────────────────────────────────

def _tess_config(settings: dict) -> str:
    psm = int(settings.get("tesseract_psm", 6))
    return f"--oem 3 --psm {psm}"


def _configure_tesseract(pyt, settings: dict) -> None:
    import os
    custom = (settings.get("tesseract_cmd") or "").strip()
    if custom:
        pyt.pytesseract.tesseract_cmd = custom
    # Imposta TESSDATA_PREFIX se configurato (per tessdata nella cartella progetto)
    tessdata = (settings.get("tessdata_prefix") or "").strip()
    if tessdata:
        os.environ.setdefault("TESSDATA_PREFIX", tessdata)


def _tess_ocr_image(path: Path, settings: dict) -> str:
    pyt = _try_pytesseract()
    if not pyt or not _try_pillow():
        return ""
    _configure_tesseract(pyt, settings)
    img = _Image.open(path)
    img = _preprocess(img)
    lang   = settings.get("lang", "ita+eng")
    config = _tess_config(settings)
    return (pyt.image_to_string(img, lang=lang, config=config) or "").strip()


def _tess_ocr_pdf(path: Path, settings: dict) -> str:
    pyt = _try_pytesseract()
    if not pyt or not _try_pillow():
        return ""
    _configure_tesseract(pyt, settings)
    lang   = settings.get("lang", "ita+eng")
    config = _tess_config(settings)
    dpi    = int(settings.get("ocr_dpi", 300))
    chunks = []

    # pdf2image (poppler)
    try:
        from pdf2image import convert_from_path
        for img in convert_from_path(str(path), dpi=dpi):
            img = _preprocess(img)
            chunks.append(pyt.image_to_string(img, lang=lang, config=config) or "")
        return "\n".join(chunks).strip()
    except ImportError:
        pass
    except Exception as e:
        LOG.warning("pdf2image fallito (%s), provo PyMuPDF…", e)

    # PyMuPDF (fitz)
    try:
        import fitz
        from io import BytesIO
        doc = fitz.open(str(path))
        for page in doc:
            pix = page.get_pixmap(dpi=dpi)
            img = _Image.open(BytesIO(pix.tobytes("png")))
            img = _preprocess(img)
            chunks.append(pyt.image_to_string(img, lang=lang, config=config) or "")
        doc.close()
        return "\n".join(chunks).strip()
    except ImportError:
        LOG.warning("Né pdf2image né PyMuPDF disponibili per rendering PDF.")
    except Exception as e:
        LOG.exception("Tesseract PDF fallito su %s", path)
    return ""


# ── EasyOCR engine ────────────────────────────────────────────────────────────

_easyocr_reader = None   # singleton per non ricaricare i modelli ogni volta


def _get_easyocr_reader(langs: list[str]):
    global _easyocr_reader
    if _easyocr_reader is not None:
        return _easyocr_reader
    easyocr = _try_easyocr()
    if not easyocr:
        return None
    LOG.info("EasyOCR: caricamento modelli per lingue %s (prima volta: download automatico)…", langs)
    _easyocr_reader = easyocr.Reader(langs, gpu=False, verbose=False)
    return _easyocr_reader


def _easyocr_image(path: Path, settings: dict) -> str:
    langs = settings.get("easyocr_langs", ["it", "en"])
    reader = _get_easyocr_reader(langs)
    if not reader:
        return ""
    if not _try_pillow():
        return ""
    try:
        img = _Image.open(path)
        img = _preprocess(img)
        import numpy as np
        results = reader.readtext(np.array(img), detail=0, paragraph=True)
        return "\n".join(results).strip()
    except Exception as e:
        LOG.exception("EasyOCR immagine fallito su %s", path)
        return ""


def _easyocr_pdf(path: Path, settings: dict) -> str:
    langs = settings.get("easyocr_langs", ["it", "en"])
    reader = _get_easyocr_reader(langs)
    if not reader or not _try_pillow():
        return ""
    dpi    = int(settings.get("ocr_dpi", 300))
    chunks = []

    import numpy as np

    # pdf2image
    try:
        from pdf2image import convert_from_path
        for img in convert_from_path(str(path), dpi=dpi):
            img = _preprocess(img)
            results = reader.readtext(np.array(img), detail=0, paragraph=True)
            chunks.append("\n".join(results))
        return "\n".join(chunks).strip()
    except ImportError:
        pass
    except Exception as e:
        LOG.warning("EasyOCR + pdf2image fallito (%s), provo PyMuPDF…", e)

    # PyMuPDF
    try:
        import fitz
        from io import BytesIO
        doc = fitz.open(str(path))
        for page in doc:
            pix = page.get_pixmap(dpi=dpi)
            img = _Image.open(BytesIO(pix.tobytes("png")))
            img = _preprocess(img)
            results = reader.readtext(np.array(img), detail=0, paragraph=True)
            chunks.append("\n".join(results))
        doc.close()
        return "\n".join(chunks).strip()
    except ImportError:
        LOG.warning("Né pdf2image né PyMuPDF disponibili per rendering PDF.")
    except Exception as e:
        LOG.exception("EasyOCR PDF fallito su %s", path)
    return ""


# ── public API ────────────────────────────────────────────────────────────────

@dataclass
class OcrResult:
    text: str
    used_ocr: bool
    method: str
    error: str | None = None


def ocr_image(path: str | Path) -> OcrResult:
    """OCR su immagine (JPEG, PNG, TIFF, BMP). Usa il motore disponibile."""
    settings = load_app_settings().get("ocr", {})
    if not settings.get("enabled", True):
        return OcrResult("", False, "noop", "OCR disabilitato da configurazione.")

    path = Path(path)
    engine = ocr_engine_name()

    if engine == "tesseract":
        try:
            text = _tess_ocr_image(path, settings)
            return OcrResult(text, bool(text), "tesseract_image",
                             None if text else "Tesseract non ha prodotto testo.")
        except Exception as e:
            LOG.exception("Tesseract immagine fallito")
            return OcrResult("", False, "tesseract_image", str(e))

    if engine == "easyocr":
        try:
            text = _easyocr_image(path, settings)
            return OcrResult(text, bool(text), "easyocr_image",
                             None if text else "EasyOCR non ha prodotto testo.")
        except Exception as e:
            LOG.exception("EasyOCR immagine fallito")
            return OcrResult("", False, "easyocr_image", str(e))

    return OcrResult("", False, "unavailable",
                     "Nessun motore OCR disponibile. "
                     "Installa Tesseract (https://github.com/UB-Mannheim/tesseract/wiki) "
                     "oppure esegui: pip install easyocr")


def ocr_pdf(path: str | Path) -> OcrResult:
    """OCR su PDF scansionato. Usa il motore disponibile."""
    settings = load_app_settings().get("ocr", {})
    if not settings.get("enabled", True):
        return OcrResult("", False, "noop", "OCR disabilitato da configurazione.")

    path = Path(path)
    engine = ocr_engine_name()

    if engine == "tesseract":
        try:
            text = _tess_ocr_pdf(path, settings)
            return OcrResult(text, bool(text), "tesseract_pdf",
                             None if text else "Tesseract non ha prodotto testo.")
        except Exception as e:
            LOG.exception("Tesseract PDF fallito")
            return OcrResult("", False, "tesseract_pdf", str(e))

    if engine == "easyocr":
        try:
            text = _easyocr_pdf(path, settings)
            return OcrResult(text, bool(text), "easyocr_pdf",
                             None if text else "EasyOCR non ha prodotto testo.")
        except Exception as e:
            LOG.exception("EasyOCR PDF fallito")
            return OcrResult("", False, "easyocr_pdf", str(e))

    return OcrResult("", False, "unavailable",
                     "Nessun motore OCR disponibile. "
                     "Installa Tesseract o esegui: pip install easyocr")
