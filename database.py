"""Schema SQLite + FTS5 per Octopus.

Tutte le interazioni col database passano dalla classe Database o dalle
funzioni helper qui sotto. Niente ORM: SQL diretto per restare leggeri.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator

from utils import get_logger, load_app_settings, project_path

LOG = get_logger()

# DDL principale. FTS5 è una virtual table; se non disponibile, l'app degrada
# saltando la creazione (ricerca full-text non disponibile, classificazione sì).
_DDL = [
    # --- Knowledge base ---
    """
    CREATE TABLE IF NOT EXISTS knowledge_structures (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        denominazione        TEXT NOT NULL,
        tipologia            TEXT,
        linea_organizzativa  TEXT,
        funzioni             TEXT,
        sede                 TEXT,
        email                TEXT,
        parole_chiave_raw    TEXT,
        note_instradamento   TEXT,
        priorita_base        TEXT,
        motivazione_base     TEXT,
        analisi_strategica   TEXT,
        fonte                TEXT,
        denominazione_norm   TEXT,
        source_file          TEXT,
        loaded_at            TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_ks_denom_norm ON knowledge_structures(denominazione_norm)",
    """
    CREATE TABLE IF NOT EXISTS knowledge_aliases (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        struttura_id   INTEGER REFERENCES knowledge_structures(id) ON DELETE CASCADE,
        struttura_nome TEXT NOT NULL,
        keyword        TEXT NOT NULL,
        keyword_norm   TEXT NOT NULL,
        sinonimi_raw   TEXT,
        contesto       TEXT,
        fonte_cap      TEXT,
        fonte_pag      TEXT,
        verificare     INTEGER DEFAULT 0,
        source_file    TEXT,
        loaded_at      TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_ka_kw_norm ON knowledge_aliases(keyword_norm)",
    "CREATE INDEX IF NOT EXISTS idx_ka_struttura ON knowledge_aliases(struttura_id)",

    # --- Pratiche operative ---
    """
    CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename       TEXT,
        file_type      TEXT,
        path           TEXT,
        sha256         TEXT,
        oggetto        TEXT,
        mittente       TEXT,
        destinatario   TEXT,
        created_at     TEXT DEFAULT CURRENT_TIMESTAMP,
        status         TEXT DEFAULT 'pending',
        error_msg      TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_doc_created ON documents(created_at)",
    "CREATE INDEX IF NOT EXISTS idx_doc_sha     ON documents(sha256)",
    """
    CREATE TABLE IF NOT EXISTS emails (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        document_id        INTEGER REFERENCES documents(id) ON DELETE CASCADE,
        msg_id             TEXT,
        from_addr          TEXT,
        to_addrs           TEXT,
        subject            TEXT,
        date               TEXT,
        body_plain         TEXT,
        attachments_count  INTEGER DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS extracted_texts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        document_id        INTEGER REFERENCES documents(id) ON DELETE CASCADE,
        text               TEXT,
        char_count         INTEGER,
        extraction_method  TEXT,
        ocr_used           INTEGER DEFAULT 0,
        extracted_at       TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """,

    # --- Classificazione e audit ---
    """
    CREATE TABLE IF NOT EXISTS classifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        document_id        INTEGER REFERENCES documents(id) ON DELETE CASCADE,
        ufficio_suggerito  TEXT,
        score              INTEGER,
        priorita           TEXT,
        criticita          TEXT,
        motivazione        TEXT,
        fonti_json         TEXT,
        alternative_json   TEXT,
        co_routing_json    TEXT,
        unita_operative_json TEXT,
        ufficio_confermato TEXT,
        confermato_at      TEXT,
        operatore_note     TEXT,
        created_at         TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_cls_doc      ON classifications(document_id)",
    "CREATE INDEX IF NOT EXISTS idx_cls_priorita ON classifications(priorita)",
    """
    CREATE TABLE IF NOT EXISTS keywords_found (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        classification_id  INTEGER REFERENCES classifications(id) ON DELETE CASCADE,
        keyword            TEXT,
        matched_text       TEXT,
        source             TEXT,
        confidence         REAL,
        struttura_id       INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS routing_feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        classification_id     INTEGER REFERENCES classifications(id) ON DELETE CASCADE,
        suggerimento_corretto INTEGER,
        motivo_correzione     TEXT,
        operatore             TEXT,
        created_at            TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        action       TEXT,
        entity       TEXT,
        entity_id    INTEGER,
        payload_json TEXT,
        at           TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """,
]

_FTS_DDL = [
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
        filename, oggetto, mittente, content='documents', content_rowid='id'
    )
    """,
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS extracted_texts_fts USING fts5(
        text, content='extracted_texts', content_rowid='id'
    )
    """,
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_structures_fts USING fts5(
        denominazione, funzioni, parole_chiave_raw,
        content='knowledge_structures', content_rowid='id'
    )
    """,
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_aliases_fts USING fts5(
        keyword, sinonimi_raw, contesto,
        content='knowledge_aliases', content_rowid='id'
    )
    """,
]

# Trigger per tenere allineate le FTS shadow tables
_FTS_TRIGGERS = [
    # documents
    """
    CREATE TRIGGER IF NOT EXISTS docs_ai AFTER INSERT ON documents BEGIN
      INSERT INTO documents_fts(rowid, filename, oggetto, mittente)
      VALUES (new.id, new.filename, new.oggetto, new.mittente);
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS docs_ad AFTER DELETE ON documents BEGIN
      INSERT INTO documents_fts(documents_fts, rowid, filename, oggetto, mittente)
      VALUES('delete', old.id, old.filename, old.oggetto, old.mittente);
    END
    """,
    # extracted_texts
    """
    CREATE TRIGGER IF NOT EXISTS et_ai AFTER INSERT ON extracted_texts BEGIN
      INSERT INTO extracted_texts_fts(rowid, text) VALUES (new.id, new.text);
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS et_ad AFTER DELETE ON extracted_texts BEGIN
      INSERT INTO extracted_texts_fts(extracted_texts_fts, rowid, text)
      VALUES('delete', old.id, old.text);
    END
    """,
    # knowledge_structures
    """
    CREATE TRIGGER IF NOT EXISTS ks_ai AFTER INSERT ON knowledge_structures BEGIN
      INSERT INTO knowledge_structures_fts(rowid, denominazione, funzioni, parole_chiave_raw)
      VALUES (new.id, new.denominazione, new.funzioni, new.parole_chiave_raw);
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS ks_ad AFTER DELETE ON knowledge_structures BEGIN
      INSERT INTO knowledge_structures_fts(knowledge_structures_fts, rowid, denominazione, funzioni, parole_chiave_raw)
      VALUES('delete', old.id, old.denominazione, old.funzioni, old.parole_chiave_raw);
    END
    """,
    # knowledge_aliases
    """
    CREATE TRIGGER IF NOT EXISTS ka_ai AFTER INSERT ON knowledge_aliases BEGIN
      INSERT INTO knowledge_aliases_fts(rowid, keyword, sinonimi_raw, contesto)
      VALUES (new.id, new.keyword, new.sinonimi_raw, new.contesto);
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS ka_ad AFTER DELETE ON knowledge_aliases BEGIN
      INSERT INTO knowledge_aliases_fts(knowledge_aliases_fts, rowid, keyword, sinonimi_raw, contesto)
      VALUES('delete', old.id, old.keyword, old.sinonimi_raw, old.contesto);
    END
    """,
]


def _resolve_db_path(db_path: str | Path | None = None) -> Path:
    if db_path is None:
        settings = load_app_settings()
        db_path = settings.get("paths", {}).get("database_file", "data/octopus.db")
    p = Path(db_path)
    if not p.is_absolute():
        p = project_path(str(p))
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def has_fts5(conn: sqlite3.Connection) -> bool:
    """Verifica se SQLite ha FTS5 compilato dentro."""
    try:
        conn.execute("CREATE VIRTUAL TABLE _fts_probe USING fts5(x)")
        conn.execute("DROP TABLE _fts_probe")
        return True
    except sqlite3.OperationalError:
        return False


def init_db(db_path: str | Path | None = None) -> Path:
    """Crea (idempotente) tutte le tabelle. Restituisce il path effettivo."""
    p = _resolve_db_path(db_path)
    with sqlite3.connect(p) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        for stmt in _DDL:
            conn.execute(stmt)
        cols = {r[1] for r in conn.execute("PRAGMA table_info(classifications)").fetchall()}
        if "unita_operative_json" not in cols:
            conn.execute("ALTER TABLE classifications ADD COLUMN unita_operative_json TEXT")
        if has_fts5(conn):
            for stmt in _FTS_DDL:
                conn.execute(stmt)
            for stmt in _FTS_TRIGGERS:
                conn.execute(stmt)
            LOG.info("DB inizializzato con supporto FTS5: %s", p)
        else:
            LOG.warning("FTS5 non disponibile in questa build SQLite: ricerca full-text degradata. DB: %s", p)
        conn.commit()
    return p


@contextmanager
def connect(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager per ottenere una connessione con foreign keys ON."""
    p = _resolve_db_path(db_path)
    conn = sqlite3.connect(p)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# CRUD di servizio
# ---------------------------------------------------------------------------

def insert_document(conn: sqlite3.Connection, **fields: Any) -> int:
    cur = conn.execute(
        """INSERT INTO documents (filename, file_type, path, sha256, oggetto,
                                  mittente, destinatario, status, error_msg)
           VALUES (:filename, :file_type, :path, :sha256, :oggetto,
                   :mittente, :destinatario, :status, :error_msg)""",
        {
            "filename": fields.get("filename"),
            "file_type": fields.get("file_type"),
            "path": fields.get("path"),
            "sha256": fields.get("sha256"),
            "oggetto": fields.get("oggetto"),
            "mittente": fields.get("mittente"),
            "destinatario": fields.get("destinatario"),
            "status": fields.get("status", "processed"),
            "error_msg": fields.get("error_msg"),
        },
    )
    return cur.lastrowid


def insert_extracted_text(conn: sqlite3.Connection, document_id: int, text: str,
                          method: str, ocr_used: bool) -> int:
    cur = conn.execute(
        """INSERT INTO extracted_texts (document_id, text, char_count, extraction_method, ocr_used)
           VALUES (?, ?, ?, ?, ?)""",
        (document_id, text or "", len(text or ""), method, 1 if ocr_used else 0),
    )
    return cur.lastrowid


def insert_classification(conn: sqlite3.Connection, document_id: int, result: dict[str, Any]) -> int:
    cur = conn.execute(
        """INSERT INTO classifications
            (document_id, ufficio_suggerito, score, priorita, criticita,
             motivazione, fonti_json, alternative_json, co_routing_json,
             unita_operative_json)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            document_id,
            result.get("ufficio_suggerito"),
            int(result.get("score", 0)),
            result.get("priorita"),
            result.get("criticita"),
            result.get("motivazione"),
            json.dumps(result.get("fonti", []), ensure_ascii=False),
            json.dumps(result.get("alternative", []), ensure_ascii=False),
            json.dumps(result.get("co_routing", []), ensure_ascii=False),
            json.dumps(result.get("unita_operative", []), ensure_ascii=False),
        ),
    )
    classification_id = cur.lastrowid
    for kw in result.get("keyword_rilevanti", []):
        conn.execute(
            """INSERT INTO keywords_found
                (classification_id, keyword, matched_text, source, confidence, struttura_id)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                classification_id,
                kw.get("keyword"),
                kw.get("matched_text"),
                kw.get("source"),
                float(kw.get("confidence", 0.0)),
                kw.get("struttura_id"),
            ),
        )
    return classification_id


def confirm_classification(conn: sqlite3.Connection, classification_id: int,
                           ufficio_confermato: str, note: str | None,
                           operatore: str | None) -> None:
    conn.execute(
        """UPDATE classifications
              SET ufficio_confermato = ?, confermato_at = CURRENT_TIMESTAMP, operatore_note = ?
            WHERE id = ?""",
        (ufficio_confermato, note, classification_id),
    )
    conn.execute(
        """INSERT INTO audit_log (action, entity, entity_id, payload_json)
           VALUES (?, ?, ?, ?)""",
        (
            "confirm",
            "classification",
            classification_id,
            json.dumps({"ufficio_confermato": ufficio_confermato, "operatore": operatore}, ensure_ascii=False),
        ),
    )


def save_feedback(conn: sqlite3.Connection, classification_id: int,
                  corretto: bool, motivo: str | None, operatore: str | None) -> int:
    cur = conn.execute(
        """INSERT INTO routing_feedback
            (classification_id, suggerimento_corretto, motivo_correzione, operatore)
           VALUES (?, ?, ?, ?)""",
        (classification_id, 1 if corretto else 0, motivo, operatore),
    )
    return cur.lastrowid


def fetch_all(conn: sqlite3.Connection, sql: str, params: Iterable[Any] = ()) -> list[sqlite3.Row]:
    return list(conn.execute(sql, tuple(params)))


def clear_knowledge(conn: sqlite3.Connection) -> None:
    """Svuota knowledge_* prima di una ricarica completa."""
    conn.execute("DELETE FROM knowledge_aliases")
    conn.execute("DELETE FROM knowledge_structures")
