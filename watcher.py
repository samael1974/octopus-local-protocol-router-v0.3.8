"""watcher.py — Monitoraggio automatico cartella inbox per Octopus.

Monitora data/inbox/ per nuovi file (PDF, immagini, DOCX, EML).
Ogni file nuovo viene processato automaticamente: OCR → classificazione → DB.
Il file viene poi spostato in data/processed/ o data/errors/.

Dipendenza aggiuntiva: pip install watchdog plyer

Avvio:
    python watcher.py

Tenere aperto in background (o configurare come servizio Windows con NSSM).
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path

from utils import get_logger, load_app_settings, project_path, sha256_text
from document_parser import extract
from classifier import classify
from database import connect, insert_document, insert_extracted_text, insert_classification
from email_parser import parse_eml_bytes

LOG = get_logger()

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".eml", ".txt"}


def _process_file(filepath: Path) -> bool:
    """Processa un singolo file. Ritorna True se successo, False se errore."""
    LOG.info("Watcher: inizio processamento %s", filepath.name)
    try:
        # Estrazione testo
        result = extract(filepath)

        if not result.text or len(result.text.strip()) < 5:
            LOG.warning("Watcher: testo insufficiente in %s (errore: %s)", filepath.name, result.error)
            return False

        # Classificazione
        classification = classify(result.text)

        # Persistenza
        with connect() as conn:
            doc_id = insert_document(
                conn,
                filename=filepath.name,
                file_type=result.file_type,
                path=str(filepath),
                sha256=sha256_text(result.text),
                oggetto=filepath.stem,
                mittente="(inbox automatica)",
                destinatario=None,
                status="processed",
                error_msg=result.error,
            )
            insert_extracted_text(conn, doc_id, result.text,
                                  result.extraction_method, result.ocr_used)
            cls_id = insert_classification(conn, doc_id, classification)

        ufficio = classification.get("ufficio_suggerito") or "sconosciuto"
        score = classification.get("score", 0)
        LOG.info("Watcher: %s → %s (score %d, cls_id %d)",
                 filepath.name, ufficio, score, cls_id)

        # Notifica opzionale (richiede `plyer`)
        _notify(filepath.name, ufficio, score)

        return True

    except Exception as e:
        LOG.exception("Watcher: errore processamento %s: %s", filepath.name, e)
        return False


def _notify(filename: str, ufficio: str, score: int) -> None:
    """Notifica toast Windows (opzionale — richiede plyer)."""
    try:
        from plyer import notification  # type: ignore
        notification.notify(
            title="Octopus — Nuovo documento",
            message=f"{filename}\n→ {ufficio} (score {score})",
            app_name="Octopus Router",
            timeout=5,
        )
    except Exception:
        pass  # plyer non installato o notifica non supportata


class _FileHandler:
    """Handler per gli eventi watchdog."""

    def __init__(self, inbox: Path, processed: Path, errors: Path) -> None:
        self.inbox = inbox
        self.processed = processed
        self.errors = errors

    def on_created(self, event) -> None:  # type: ignore[override]
        if event.is_directory:
            return
        filepath = Path(event.src_path)
        if filepath.suffix.lower() not in SUPPORTED_EXTENSIONS:
            LOG.debug("Watcher: file ignorato (estensione non supportata): %s", filepath.name)
            return

        # Attende che il file sia completamente scritto (evita race condition scanner)
        time.sleep(1.5)

        dest_dir = self.processed if _process_file(filepath) else self.errors
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / filepath.name
        # evita sovrascrittura se file già esiste
        if dest.exists():
            dest = dest_dir / f"{filepath.stem}_{int(time.time())}{filepath.suffix}"
        shutil.move(str(filepath), dest)
        LOG.info("Watcher: file spostato in %s", dest)


def run_watcher() -> None:
    """Avvia il watcher in foreground. Ctrl+C per fermare."""
    try:
        from watchdog.observers import Observer  # type: ignore
        from watchdog.events import FileSystemEventHandler  # type: ignore
    except ImportError:
        LOG.error("watchdog non installato. Esegui: pip install watchdog")
        return

    settings = load_app_settings()
    inbox = project_path("data/inbox")
    processed = project_path("data/processed")
    errors = project_path("data/errors")
    inbox.mkdir(parents=True, exist_ok=True)
    processed.mkdir(parents=True, exist_ok=True)
    errors.mkdir(parents=True, exist_ok=True)

    # Processa eventuali file già presenti all'avvio
    existing = [f for f in inbox.iterdir()
                if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS]
    if existing:
        LOG.info("Watcher: trovati %d file esistenti in inbox, processo...", len(existing))
        for f in existing:
            dest_dir = processed if _process_file(f) else errors
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), dest_dir / f.name)

    # Avvia il monitoraggio
    handler_instance = _FileHandler(inbox, processed, errors)

    # Adatta l'handler watchdog
    class _WatchdogAdapter(FileSystemEventHandler):
        def __init__(self, inner: _FileHandler) -> None:
            super().__init__()
            self._inner = inner

        def on_created(self, event) -> None:
            self._inner.on_created(event)

    observer = Observer()
    observer.schedule(_WatchdogAdapter(handler_instance), str(inbox), recursive=False)
    observer.start()
    LOG.info("Watcher avviato. Cartella monitorata: %s  |  Ctrl+C per fermare.", inbox)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
    LOG.info("Watcher fermato.")


if __name__ == "__main__":
    run_watcher()
