"""Test OCR: verifica che degradi senza crashare se Tesseract manca."""

from ocr import is_tesseract_available, ocr_image


def test_ocr_image_inesistente_non_crasha(tmp_path):
    fake = tmp_path / "nope.png"
    r = ocr_image(fake)
    # Se Tesseract non c'e' -> 'unavailable'; se c'e' ma il file non esiste -> errore catturato
    assert r.text == ""
    assert r.used_ocr is False


def test_is_tesseract_available_bool():
    # ritorna sempre un bool, anche quando Tesseract non e' installato
    assert isinstance(is_tesseract_available(), bool)
