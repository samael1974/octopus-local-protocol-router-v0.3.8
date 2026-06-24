"""Test su DB: creazione, FTS5, export CSV/JSON."""

import csv
import json
from pathlib import Path

from classifier import classify
from database import connect, init_db, insert_classification, insert_document
from export import export_csv, export_json
from utils import sha256_text


def test_db_inizializzato_idempotente():
    p1 = init_db()
    p2 = init_db()
    assert Path(p1).exists()
    assert p1 == p2


def test_fts5_keyword_structures():
    # ricerca FTS5 su denominazioni della knowledge: "affari" deve trovare Affari Generali
    with connect() as c:
        try:
            rows = c.execute(
                "SELECT denominazione FROM knowledge_structures_fts WHERE knowledge_structures_fts MATCH ?",
                ("affari",),
            ).fetchall()
        except Exception:
            # FTS5 potrebbe non essere compilato in alcune build; in tal caso skip
            import pytest
            pytest.skip("FTS5 non disponibile su questa build SQLite")
    nomi = {r[0] for r in rows}
    assert any("Affari Generali" in n for n in nomi)


def test_inserimento_pratica_e_export_csv(tmp_path):
    testo = "Richiesta di accesso agli atti."
    res = classify(testo)
    with connect() as conn:
        doc_id = insert_document(conn, filename="demo.txt", file_type="text",
                                 path=None, sha256=sha256_text(testo),
                                 oggetto="Demo accesso atti", mittente="utente.demo@example.it",
                                 destinatario=None, status="processed", error_msg=None)
        from database import insert_extracted_text
        insert_extracted_text(conn, doc_id, testo, "raw_read", False)
        cls_id = insert_classification(conn, doc_id, res)
        assert cls_id > 0
    # export CSV
    path = export_csv()
    assert Path(path).exists()
    with open(path, "r", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) >= 1
    assert rows[0]["ufficio_suggerito"]


def test_export_json():
    path = export_json()
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    assert isinstance(data, list)
