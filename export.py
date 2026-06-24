"""Export delle pratiche in CSV / Excel / JSON.

Tutti gli export rimangono in data/exports/. Niente upload remoti.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from database import connect
from utils import get_logger, load_app_settings, project_path

LOG = get_logger()

EXPORT_COLUMNS = [
    "id_pratica", "data", "filename", "oggetto", "mittente",
    "ufficio_suggerito", "ufficio_confermato", "score",
    "priorita", "criticita", "keyword", "fonti", "note_operatore",
]


def _query_classifications(filtri: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    where: list[str] = []
    params: list[Any] = []
    f = filtri or {}
    if f.get("data_da"):
        where.append("c.created_at >= ?")
        params.append(f["data_da"])
    if f.get("data_a"):
        where.append("c.created_at <= ?")
        params.append(f["data_a"])
    if f.get("priorita"):
        where.append("c.priorita = ?")
        params.append(f["priorita"])
    if f.get("ufficio"):
        where.append("(c.ufficio_suggerito LIKE ? OR c.ufficio_confermato LIKE ?)")
        params.append(f"%{f['ufficio']}%")
        params.append(f"%{f['ufficio']}%")
    sql = """
        SELECT c.id, c.created_at, d.filename, d.oggetto, d.mittente,
               c.ufficio_suggerito, c.ufficio_confermato, c.score,
               c.priorita, c.criticita, c.fonti_json, c.operatore_note,
               c.id AS cls_id
          FROM classifications c
          LEFT JOIN documents d ON d.id = c.document_id
    """
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY c.created_at DESC"
    out: list[dict[str, Any]] = []
    with connect() as conn:
        for r in conn.execute(sql, tuple(params)):
            kw_rows = conn.execute(
                "SELECT keyword FROM keywords_found WHERE classification_id = ?",
                (r["cls_id"],),
            ).fetchall()
            keywords = ", ".join(sorted({k[0] for k in kw_rows if k[0]}))
            try:
                fonti = ", ".join(json.loads(r["fonti_json"] or "[]"))
            except Exception:
                fonti = r["fonti_json"] or ""
            out.append({
                "id_pratica": r["id"],
                "data": r["created_at"],
                "filename": r["filename"] or "",
                "oggetto": r["oggetto"] or "",
                "mittente": r["mittente"] or "",
                "ufficio_suggerito": r["ufficio_suggerito"] or "",
                "ufficio_confermato": r["ufficio_confermato"] or "",
                "score": r["score"] or 0,
                "priorita": r["priorita"] or "",
                "criticita": r["criticita"] or "",
                "keyword": keywords,
                "fonti": fonti,
                "note_operatore": r["operatore_note"] or "",
            })
    return out


def _ensure_export_path(filename: str) -> Path:
    settings = load_app_settings()
    base = project_path(settings["paths"]["exports_dir"])
    base.mkdir(parents=True, exist_ok=True)
    return base / filename


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def export_csv(filtri: dict[str, Any] | None = None) -> Path:
    rows = _query_classifications(filtri)
    path = _ensure_export_path(f"pratiche_{_timestamp()}.csv")
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=EXPORT_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    LOG.info("Export CSV -> %s (%d righe)", path, len(rows))
    return path


def export_json(filtri: dict[str, Any] | None = None) -> Path:
    rows = _query_classifications(filtri)
    path = _ensure_export_path(f"pratiche_{_timestamp()}.json")
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    LOG.info("Export JSON -> %s (%d righe)", path, len(rows))
    return path


def export_excel(filtri: dict[str, Any] | None = None) -> Path:
    """Richiede pandas+openpyxl. Se mancanti, fallback a CSV con warning."""
    rows = _query_classifications(filtri)
    try:
        import pandas as pd  # type: ignore
    except ImportError:
        LOG.warning("pandas non installato: fallback a CSV.")
        return export_csv(filtri)
    df = pd.DataFrame(rows, columns=EXPORT_COLUMNS)
    path = _ensure_export_path(f"pratiche_{_timestamp()}.xlsx")
    try:
        df.to_excel(path, index=False, engine="openpyxl")
    except ImportError:
        LOG.warning("openpyxl non installato: fallback a CSV.")
        return export_csv(filtri)
    LOG.info("Export Excel -> %s (%d righe)", path, len(rows))
    return path
