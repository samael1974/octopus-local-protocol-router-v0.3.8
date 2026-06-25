"""Motore di estrazione keyword dal testo.

Strategia:
1. Match esatto con WORD BOUNDARY (regex \b...\b) di tutte le keyword
   principali e dei sinonimi caricati da knowledge_aliases. Questo evita
   falsi positivi del tipo "PRI" che matcha "PRIma" o "TB" che matcha
   "esTBnsione" o "DEU" che matcha "DEUtero".
2. Match fuzzy con rapidfuzz come fallback per multi-word con refusi.
3. Ogni hit riporta: keyword canonica, testo trovato, struttura, confidence, fonte.

L'output e' il "carburante" del classifier.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Iterable

from database import connect
from utils import get_logger, load_app_settings, normalize_text

LOG = get_logger()

try:
    from rapidfuzz import fuzz
    _HAS_RAPIDFUZZ = True
except ImportError:  # degrada a ricerca substring soltanto
    _HAS_RAPIDFUZZ = False
    LOG.warning("rapidfuzz non installato: fuzzy matching disabilitato. Installa con `pip install rapidfuzz`.")


@dataclass
class KeywordHit:
    keyword: str            # forma canonica (la keyword principale del DB)
    matched_text: str       # frammento di testo in cui e' stata trovata
    source: str             # 'exact_keyword' | 'exact_alias' | 'fuzzy'
    confidence: float       # 0.0 - 1.0
    struttura_id: int | None
    struttura_nome: str
    fonte_cap: str = ""
    fonte_pag: str = ""

    def to_dict(self) -> dict:
        return {
            "keyword": self.keyword,
            "matched_text": self.matched_text,
            "source": self.source,
            "confidence": round(self.confidence, 3),
            "struttura_id": self.struttura_id,
            "struttura_nome": self.struttura_nome,
            "fonte_cap": self.fonte_cap,
            "fonte_pag": self.fonte_pag,
        }


def _split_sinonimi(raw: str) -> list[str]:
    """I sinonimi nel file ALIAS sono separati da ';' (occasionalmente ',')."""
    if not raw:
        return []
    parts: list[str] = []
    for chunk in raw.replace(",", ";").split(";"):
        s = chunk.strip()
        if s:
            parts.append(s)
    return parts


_ALIAS_CACHE: dict[str, object] = {"stamp": None, "index": None}


def _load_alias_index(conn: sqlite3.Connection) -> list[dict]:
    """Carica le righe knowledge_aliases con cache in memoria.

    Fix v0.3 (performance): prima le ~770 righe venivano rilette da SQLite e
    rinormalizzate a OGNI classificazione. La cache è invalidata quando cambia
    il timestamp di caricamento della knowledge (MAX(loaded_at))."""
    stamp_row = conn.execute("SELECT MAX(loaded_at) FROM knowledge_aliases").fetchone()
    stamp = stamp_row[0] if stamp_row else None
    if stamp is not None and _ALIAS_CACHE["stamp"] == stamp and _ALIAS_CACHE["index"]:
        return _ALIAS_CACHE["index"]  # type: ignore[return-value]
    rows = conn.execute(
        """SELECT id, struttura_id, struttura_nome, keyword, keyword_norm,
                  sinonimi_raw, fonte_cap, fonte_pag
             FROM knowledge_aliases"""
    ).fetchall()
    index: list[dict] = []
    for r in rows:
        sinonimi = _split_sinonimi(r["sinonimi_raw"] or "")
        index.append({
            "id": r["id"],
            "struttura_id": r["struttura_id"],
            "struttura_nome": r["struttura_nome"],
            "keyword": r["keyword"],
            "keyword_norm": normalize_text(r["keyword"]),
            "sinonimi_norm": [normalize_text(s) for s in sinonimi],
            "sinonimi_raw": sinonimi,
            "fonte_cap": r["fonte_cap"] or "",
            "fonte_pag": r["fonte_pag"] or "",
        })
    _ALIAS_CACHE["stamp"] = stamp
    _ALIAS_CACHE["index"] = index
    return index


def _excerpt(text_norm: str, needle_norm: str, window: int = 60) -> str:
    """Estrae un frammento di testo intorno alla posizione del match (normalizzato)."""
    pos = text_norm.find(needle_norm)
    if pos < 0:
        return needle_norm
    start = max(0, pos - window)
    end = min(len(text_norm), pos + len(needle_norm) + window)
    snippet = text_norm[start:end].strip()
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(text_norm) else ""
    return f"{prefix}{snippet}{suffix}"


@lru_cache(maxsize=None)  # v0.3.6 (C1): i needle sono ~5.600, con 4096 la cache
# andava in thrashing permanente (~4.700 ricompilazioni regex a OGNI classify,
# 96% del tempo totale). Illimitata: ~5.600 pattern compilati una sola volta.
def _kw_pattern(needle_norm: str) -> re.Pattern[str]:
    """Costruisce la regex con word-boundary per una keyword normalizzata.

    \\b in Python matcha al confine alfanumerico. Per stringhe che iniziano/
    finiscono con caratteri non alfanumerici (rari nei nostri alias) usiamo
    una lookaround che simula \\b in modo robusto.
    """
    return re.compile(r"(?<!\w)" + re.escape(needle_norm) + r"(?!\w)")


def _word_match(text_norm: str, needle_norm: str) -> bool:
    """True se needle compare in text come parola intera (no substring di parola)."""
    if not needle_norm:
        return False
    return _kw_pattern(needle_norm).search(text_norm) is not None


def _find_word_match(text_norm: str, needle_norm: str) -> re.Match[str] | None:
    """Restituisce il primo match come parola intera, se presente."""
    if not needle_norm:
        return None
    return _kw_pattern(needle_norm).search(text_norm)


_NEGATION_CUES = (
    "non riguarda",
    "non si tratta di",
    "non attiene a",
    "non concerne",
    "non e oggetto",
    "non risultano",
    "non sono presenti",
    "non emergono",
    "non si rilevano",
    "non è oggetto",
    "escluso",
    "esclusa",
    "esclusi",
    "escluse",
)

_NEGATION_BREAKS = {"ma", "pero", "però", "tuttavia", "invece"}


def _is_negated_signal(text_norm: str, match_start: int, *, window: int = 150) -> bool:
    """True se il match cade nello scope di una negazione amministrativa.

    Il titolario contiene molte parole generiche: se il testo dice
    "non riguarda manutenzione...", quel segnale non deve diventare prova.
    """
    before = text_norm[max(0, match_start - window):match_start]
    best_pos = -1
    for cue in _NEGATION_CUES:
        pos = before.rfind(normalize_text(cue))
        if pos > best_pos:
            best_pos = pos
    if best_pos < 0:
        return False
    tail = before[best_pos:]
    return not any(f" {marker} " in f" {tail} " for marker in _NEGATION_BREAKS)


_ARCHIVE_META_SIGNALS = {
    "titolario",
    "classificazione",
    "protocollo",
    "protocollazione",
    "pratica",
    "documentazione",
    "istruttoria",
    "fascicolo",
    "fascicolazione",
    "gestione documentale",
}

_ARCHIVE_STRONG_SIGNALS = (
    "archivio storico",
    "archivio di deposito",
    "archivio centrale",
    "scarto d archivio",
    "conservazione digitale",
    "versamento archivistico",
    "massimario di scarto",
    "fascicolazione archivistica",
    "gestione archivio",
)


def _has_strong_archive_signal(text_norm: str) -> bool:
    return any(_word_match(text_norm, normalize_text(term)) for term in _ARCHIVE_STRONG_SIGNALS)


def _is_archive_meta_only_signal(struttura_nome: str, signal_norm: str, text_norm: str) -> bool:
    if not struttura_nome.startswith("I.8 - Archivio"):
        return False
    if _has_strong_archive_signal(text_norm):
        return False
    return signal_norm in _ARCHIVE_META_SIGNALS


def extract_keywords(text: str, *, conn: sqlite3.Connection | None = None,
                     fuzzy_threshold: int | None = None) -> list[KeywordHit]:
    """Estrazione keyword dal testo dato.

    - conn opzionale: se None apre una nuova connessione.
    - fuzzy_threshold opzionale: se None usa quello in app_settings.
    """
    if not text or not text.strip():
        return []
    if fuzzy_threshold is None:
        fuzzy_threshold = int(load_app_settings().get("matching", {}).get("fuzzy_threshold", 85))

    text_norm = normalize_text(text)
    tokens = set(text_norm.split())

    own_conn = False
    if conn is None:
        conn = _open_conn()
        own_conn = True
    try:
        index = _load_alias_index(conn)
    finally:
        if own_conn:
            conn.close()

    hits: list[KeywordHit] = []
    seen: set[tuple[str, int | None]] = set()  # (keyword, struttura_id) dedup
    seen_signal: set[tuple[str, int | None]] = set()  # (termine realmente visto, struttura)

    def _add_hit(row: dict, *, signal_norm: str, keyword: str, source: str,
                 confidence: float, match_start: int) -> None:
        struttura_id = row["struttura_id"]
        struttura_nome = row["struttura_nome"]
        if _is_negated_signal(text_norm, match_start):
            return
        if _is_archive_meta_only_signal(struttura_nome, signal_norm, text_norm):
            return
        signal_key = (signal_norm, struttura_id)
        if signal_key in seen_signal:
            return
        key = (keyword, struttura_id)
        if key in seen:
            return
        hits.append(KeywordHit(
            keyword=keyword,
            matched_text=_excerpt(text_norm, signal_norm),
            source=source,
            confidence=confidence,
            struttura_id=struttura_id,
            struttura_nome=struttura_nome,
            fonte_cap=row["fonte_cap"],
            fonte_pag=row["fonte_pag"],
        ))
        seen.add(key)
        seen_signal.add(signal_key)

    # 1) Prima tutte le keyword canoniche. In titolario gli alias sono spesso
    # cross-link della stessa voce: se li valutiamo prima, una sola parola
    # presente ("valutazione") genera molte prove artificiali ("risorse umane",
    # "personale", ...). La scansione a fasi conserva il termine realmente visto.
    for row in index:
        kw_norm = row["keyword_norm"]
        if not kw_norm:
            continue
        m = _find_word_match(text_norm, kw_norm)
        if m:
            _add_hit(row, signal_norm=kw_norm, keyword=row["keyword"],
                     source="exact_keyword", confidence=1.0,
                     match_start=m.start())

    # 2) Poi gli alias esatti non gia' coperti dal termine canonico.
    for row in index:
        kw_norm = row["keyword_norm"]
        if not kw_norm:
            continue
        for syn_norm in row["sinonimi_norm"]:
            m = _find_word_match(text_norm, syn_norm)
            if m:
                _add_hit(row, signal_norm=syn_norm, keyword=row["keyword"],
                         source="exact_alias", confidence=0.95,
                         match_start=m.start())
                break

    # 3) Fuzzy fallback (solo per keyword principale; sinonimi gia' coperti
    #    da match esatto: il fuzzy esploderebbe il costo).
    for row in index:
        kw_norm = row["keyword_norm"]
        if not kw_norm:
            continue
        if _HAS_RAPIDFUZZ and kw_norm and " " in kw_norm:
            # match fuzzy ha senso per multi-word; per singole parole controlliamo
            # se il token compare con piccoli refusi
            score = fuzz.partial_ratio(kw_norm, text_norm)
            if score >= fuzzy_threshold:
                probe = kw_norm.split()[0]
                pos = text_norm.find(probe)
                if pos < 0:
                    pos = 0
                _add_hit(row, signal_norm=kw_norm, keyword=row["keyword"],
                         source="fuzzy", confidence=score / 100.0,
                         match_start=pos)
        elif _HAS_RAPIDFUZZ and kw_norm and kw_norm in tokens:
            # parola singola presente come token esatto: gia' coperto dal substring sopra,
            # questo ramo serve solo a calcolare un confidence intermedio in caso strano
            pass

    hits.sort(key=lambda h: h.confidence, reverse=True)
    return hits


def _open_conn() -> sqlite3.Connection:
    """Apre una connessione "diretta" (non context manager) per uso interno."""
    from database import _resolve_db_path
    p = _resolve_db_path()
    conn = sqlite3.connect(p)
    conn.row_factory = sqlite3.Row
    return conn


def hits_by_struttura(hits: Iterable[KeywordHit]) -> dict[int | None, list[KeywordHit]]:
    """Raggruppa hit per struttura_id (usato dal classifier)."""
    out: dict[int | None, list[KeywordHit]] = {}
    for h in hits:
        out.setdefault(h.struttura_id, []).append(h)
    return out
