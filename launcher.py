"""launcher.py — Entry point per il binario PyInstaller di Octopus.

Avvia Streamlit in modalita' headless programmatica.
Non usare `streamlit run app.py` da un frozen binary: non funziona.

Avvio in sviluppo:  python launcher.py
Avvio da .exe:      OctopusRouter.exe  (PyInstaller chiama main())

Implementazioni rispetto alla versione precedente:
- Cerca automaticamente una porta libera nel range 8501-8520. Se 8501 e' gia'
  occupata da un'altra istanza (es. lo sviluppatore ha lo `streamlit run`
  attivo) usa la prossima libera invece di morire silenziosamente.
- Quando frozen sotto PyInstaller, copia (se mancanti) `config/`, `knowledge/`
  e crea `data/`, `logs/` nella cartella dell'eseguibile (non in _MEIPASS che
  e' una temp dir). Cosi' DB e log persistono tra avvii.
- Stampa banner di stato in console (in modalita' debug con --console).
- Apertura browser ritardata e su porta effettivamente usata.
"""

from __future__ import annotations

import os
import socket
import sys
import shutil
import threading
import time
import webbrowser
from pathlib import Path


PORT_RANGE = range(8501, 8521)  # 20 porte fallback


def _is_port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def _find_free_port() -> int:
    for p in PORT_RANGE:
        if _is_port_free(p):
            return p
    raise RuntimeError(f"Nessuna porta libera nel range {PORT_RANGE.start}-{PORT_RANGE.stop-1}")


def _resolve_roots() -> tuple[Path, Path]:
    """Restituisce (resource_root, work_root):
    - resource_root: dove leggere config/knowledge/app.py (read-only, _MEIPASS quando frozen)
    - work_root:     dove scrivere data/, logs/ (persistente accanto all'exe)
    """
    if getattr(sys, "frozen", False):
        resource_root = Path(sys._MEIPASS)  # type: ignore[attr-defined]
        work_root = Path(sys.executable).resolve().parent
    else:
        resource_root = Path(__file__).resolve().parent
        work_root = resource_root
    return resource_root, work_root


def _ensure_writable_layout(resource_root: Path, work_root: Path) -> None:
    """Predispone la struttura `data/`, `logs/`, copia `config/` e `knowledge/`
    accanto all'exe se mancano. Idempotente.
    """
    # Cartelle scrivibili
    (work_root / "data" / "uploads").mkdir(parents=True, exist_ok=True)
    (work_root / "data" / "exports").mkdir(parents=True, exist_ok=True)
    (work_root / "logs").mkdir(parents=True, exist_ok=True)

    # Risorse read-only: copia in work_root se l'utente non le ha gia' messe li'
    if resource_root != work_root:
        for sub in ("config", "knowledge"):
            src = resource_root / sub
            dst = work_root / sub
            if src.exists() and not dst.exists():
                shutil.copytree(src, dst)


def main() -> None:
    resource_root, work_root = _resolve_roots()
    _ensure_writable_layout(resource_root, work_root)

    # CWD = work_root cosi' utils.project_path() usa la cartella accanto all'exe
    os.chdir(work_root)

    port = _find_free_port()

    banner = (
        f"\n  Octopus Local Protocol Router\n"
        f"  -----------------------------------\n"
        f"  Avvio Streamlit su  http://localhost:{port}\n"
        f"  Cartella di lavoro: {work_root}\n"
        f"  Risorse:            {resource_root}\n"
        f"  (Per chiudere: Ctrl+C in questa console oppure chiudi la finestra)\n"
    )
    print(banner, flush=True)

    sys.argv = [
        "streamlit",
        "run",
        str(resource_root / "app.py"),
        "--server.headless=true",
        f"--server.port={port}",
        "--server.address=localhost",
        "--browser.gatherUsageStats=false",
        "--theme.base=light",
    ]

    def _open_browser() -> None:
        # Attende che Streamlit serva la pagina (max ~10s)
        for _ in range(20):
            if not _is_port_free(port):
                break
            time.sleep(0.5)
        try:
            webbrowser.open(f"http://localhost:{port}")
        except Exception as e:  # difensivo
            print(f"[warn] impossibile aprire il browser: {e}", flush=True)

    threading.Thread(target=_open_browser, daemon=True).start()

    from streamlit.web import cli as stcli  # import dopo argv
    stcli.main()


if __name__ == "__main__":
    main()
