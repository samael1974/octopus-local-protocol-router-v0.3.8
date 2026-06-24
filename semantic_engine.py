"""Motore di recupero semantico (v0.3.2).

Motivazione (stress test 11/06/2026): il motore lessicale di v0.3.1 aggancia
solo keyword/alias presenti a dizionario. Su termini di dominio non previsti
(ECM, cartelle cliniche, CONSIP, impianti elevatori, SPISAL, esposto…) la
recall crolla a zero e il documento finisce "non classificato" o instradato
su una parola generica. Questo modulo aggiunge un layer di similarità
*term-weighted* che recupera la struttura più pertinente anche quando la
frase non contiene le keyword esatte.

Design:
- Default **BM25 pure-Python** (nessuna dipendenza, 100% offline, one-click).
  Il corpus di ogni struttura è: denominazione + funzioni + parole chiave +
  note di instradamento + tutte le keyword/sinonimi alias collegati.
- Backend opzionale **embeddings** (sentence-transformers): più potente sui
  sinonimi impliciti, ma scarica un modello (~100-400 MB). Caricato in modo
  pigro SOLO se `semantic.backend == "embeddings"` e la libreria è installata;
  in caso contrario degrada automaticamente a BM25 senza interrompere l'app.

Il modulo NON decide da solo l'ufficio: restituisce punteggi 0..1 per
struttura che il `classifier` fonde con il segnale lessicale (l'Atto
Aziendale prevale sempre).
"""

from __future__ import annotations

import math
import sqlite3
from dataclasses import dataclass
from functools import lru_cache
from typing import Iterable

from utils import get_logger, load_app_settings, normalize_text

LOG = get_logger()

# Stopword italiane minime: non portano segnale di routing e gonfiano i match.
_STOPWORDS = {
    "di", "a", "da", "in", "con", "su", "per", "tra", "fra", "il", "lo", "la",
    "i", "gli", "le", "un", "uno", "una", "del", "dello", "della", "dei",
    "degli", "delle", "al", "allo", "alla", "ai", "agli", "alle", "dal",
    "dallo", "dalla", "dai", "dagli", "dalle", "nel", "nello", "nella", "nei",
    "negli", "nelle", "sul", "sullo", "sulla", "sui", "sugli", "sulle", "e",
    "ed", "o", "od", "ma", "se", "che", "chi", "cui", "non", "come", "anche",
    "piu", "meno", "molto", "presso", "entro", "tutti", "tutto", "questa",
    "questo", "quella", "quello", "sono", "essere", "stato", "viene", "ha",
    "si", "ai", "loro", "suo", "sua", "delle", "alla", "alle",
}

_MIN_TOKEN_LEN = 3


def _tokenize(text: str) -> list[str]:
    toks = normalize_text(text).split()
    return [t for t in toks if len(t) >= _MIN_TOKEN_LEN and t not in _STOPWORDS]


# ---------------------------------------------------------------------------
# Indice BM25 in memoria (cache per stamp knowledge)
# ---------------------------------------------------------------------------

@dataclass
class _BM25Index:
    struttura_ids: list[int]
    struttura_nomi: list[str]
    doc_tokens: list[list[str]]
    doc_len: list[int]
    avgdl: float
    df: dict[str, int]
    idf: dict[str, float]
    n_docs: int


_INDEX_CACHE: dict[str, object] = {"stamp": None, "index": None}

_K1 = 1.5
_B = 0.75


def _build_corpus(conn: sqlite3.Connection) -> tuple[list[int], list[str], list[str]]:
    """Costruisce, per ogni struttura, il testo-corpus su cui indicizzare."""
    structs = conn.execute(
        """SELECT id, denominazione, funzioni, parole_chiave_raw,
                  note_instradamento, linea_organizzativa
             FROM knowledge_structures ORDER BY id"""
    ).fetchall()
    # keyword + sinonimi aggregati per struttura
    alias_rows = conn.execute(
        "SELECT struttura_id, keyword, sinonimi_raw FROM knowledge_aliases"
    ).fetchall()
    alias_by_struct: dict[int, list[str]] = {}
    for r in alias_rows:
        sid = r["struttura_id"]
        if sid is None:
            continue
        alias_by_struct.setdefault(sid, []).append(
            (r["keyword"] or "") + " " + (r["sinonimi_raw"] or "")
        )

    ids: list[int] = []
    nomi: list[str] = []
    corpus: list[str] = []
    for s in structs:
        sid = s["id"]
        parts = [
            s["denominazione"] or "",
            s["funzioni"] or "",
            s["parole_chiave_raw"] or "",
            s["note_instradamento"] or "",
            s["linea_organizzativa"] or "",
        ]
        parts.extend(alias_by_struct.get(sid, []))
        ids.append(sid)
        nomi.append(s["denominazione"] or "")
        corpus.append(" ".join(parts))
    return ids, nomi, corpus


def _build_index(conn: sqlite3.Connection) -> _BM25Index:
    ids, nomi, corpus = _build_corpus(conn)
    doc_tokens = [_tokenize(c) for c in corpus]
    doc_len = [len(t) for t in doc_tokens]
    n_docs = len(doc_tokens)
    avgdl = (sum(doc_len) / n_docs) if n_docs else 0.0
    df: dict[str, int] = {}
    for toks in doc_tokens:
        for t in set(toks):
            df[t] = df.get(t, 0) + 1
    idf: dict[str, float] = {}
    for t, d in df.items():
        # idf BM25 (Robertson) con +1 per restare positivo
        idf[t] = math.log(1 + (n_docs - d + 0.5) / (d + 0.5))
    return _BM25Index(
        struttura_ids=ids, struttura_nomi=nomi, doc_tokens=doc_tokens,
        doc_len=doc_len, avgdl=avgdl, df=df, idf=idf, n_docs=n_docs,
    )


def _get_index(conn: sqlite3.Connection) -> _BM25Index:
    stamp_row = conn.execute("SELECT MAX(loaded_at) FROM knowledge_structures").fetchone()
    stamp = stamp_row[0] if stamp_row else None
    if stamp is not None and _INDEX_CACHE["stamp"] == stamp and _INDEX_CACHE["index"]:
        return _INDEX_CACHE["index"]  # type: ignore[return-value]
    idx = _build_index(conn)
    _INDEX_CACHE["stamp"] = stamp
    _INDEX_CACHE["index"] = idx
    return idx


def _bm25_scores(idx: _BM25Index, query: str) -> list[float]:
    q_tokens = _tokenize(query)
    if not q_tokens or idx.n_docs == 0:
        return [0.0] * idx.n_docs
    q_set = set(q_tokens)
    scores = [0.0] * idx.n_docs
    for i, toks in enumerate(idx.doc_tokens):
        if not toks:
            continue
        # frequenze termine nel documento
        tf: dict[str, int] = {}
        for t in toks:
            if t in q_set:
                tf[t] = tf.get(t, 0) + 1
        if not tf:
            continue
        dl = idx.doc_len[i]
        denom_norm = _K1 * (1 - _B + _B * (dl / idx.avgdl)) if idx.avgdl else _K1
        s = 0.0
        for t, f in tf.items():
            idf = idx.idf.get(t, 0.0)
            s += idf * (f * (_K1 + 1)) / (f + denom_norm)
        scores[i] = s
    return scores


# ---------------------------------------------------------------------------
# Backend embeddings opzionale (lazy, degrada a BM25)
# ---------------------------------------------------------------------------

_EMB_STATE: dict[str, object] = {"model": None, "stamp": None, "matrix": None,
                                 "ids": None, "tried": False, "ok": False}


def _embeddings_available(model_name: str) -> bool:
    if _EMB_STATE["tried"]:
        return bool(_EMB_STATE["ok"])
    _EMB_STATE["tried"] = True
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore
        _EMB_STATE["model"] = SentenceTransformer(model_name)
        _EMB_STATE["ok"] = True
        LOG.info("Semantic: backend embeddings attivo (%s)", model_name)
    except Exception as exc:  # libreria assente o modello non scaricabile
        _EMB_STATE["ok"] = False
        LOG.warning("Semantic: embeddings non disponibili (%s) -> uso BM25.", exc)
    return bool(_EMB_STATE["ok"])


def _embeddings_scores(conn: sqlite3.Connection, query: str, model_name: str) -> dict[int, float] | None:
    if not _embeddings_available(model_name):
        return None
    try:
        import numpy as np  # type: ignore
        model = _EMB_STATE["model"]
        stamp_row = conn.execute("SELECT MAX(loaded_at) FROM knowledge_structures").fetchone()
        stamp = stamp_row[0] if stamp_row else None
        if _EMB_STATE["stamp"] != stamp or _EMB_STATE["matrix"] is None:
            ids, _nomi, corpus = _build_corpus(conn)
            mat = model.encode(corpus, normalize_embeddings=True)
            _EMB_STATE["matrix"] = np.asarray(mat)
            _EMB_STATE["ids"] = ids
            _EMB_STATE["stamp"] = stamp
        qv = np.asarray(model.encode([query], normalize_embeddings=True))[0]
        sims = _EMB_STATE["matrix"] @ qv  # cosine (vettori normalizzati)
        ids = _EMB_STATE["ids"]
        return {int(ids[i]): float(max(0.0, sims[i])) for i in range(len(ids))}
    except Exception as exc:
        LOG.warning("Semantic: errore embeddings (%s) -> uso BM25.", exc)
        return None


# ---------------------------------------------------------------------------
# API pubblica
# ---------------------------------------------------------------------------

@dataclass
class SemanticHit:
    struttura_id: int
    struttura_nome: str
    raw: float      # punteggio grezzo (BM25 o cosine*scala)
    norm: float     # 0..1 normalizzato per query


def semantic_rank(text: str, *, conn: sqlite3.Connection,
                  top_k: int | None = None) -> list[SemanticHit]:
    """Classifica le strutture per pertinenza semantica al testo.

    Restituisce una lista ordinata (desc per norm). `norm` è min-max sulla
    query; `raw` permette al classifier di applicare una soglia assoluta per
    evitare falsi positivi quando il testo non somiglia a nulla.
    """
    settings = load_app_settings().get("semantic", {})
    if not settings.get("enabled", True):
        return []

    idx = _get_index(conn)
    if idx.n_docs == 0:
        return []

    backend = str(settings.get("backend", "bm25")).lower()
    raw_by_id: dict[int, float] = {}

    if backend == "embeddings":
        emb = _embeddings_scores(conn, text, str(settings.get("embeddings_model",
                                "paraphrase-multilingual-MiniLM-L12-v2")))
        if emb is not None:
            # riscala cosine (0..1) su una scala comparabile a BM25 per riuso soglie
            raw_by_id = {sid: v * 10.0 for sid, v in emb.items()}

    if not raw_by_id:  # default BM25 o fallback
        scores = _bm25_scores(idx, text)
        raw_by_id = {idx.struttura_ids[i]: scores[i] for i in range(idx.n_docs)}

    max_raw = max(raw_by_id.values()) if raw_by_id else 0.0
    min_raw = min(raw_by_id.values()) if raw_by_id else 0.0
    span = (max_raw - min_raw) or 1.0

    nome_by_id = {idx.struttura_ids[i]: idx.struttura_nomi[i] for i in range(idx.n_docs)}
    hits = [
        SemanticHit(
            struttura_id=sid,
            struttura_nome=nome_by_id.get(sid, ""),
            raw=raw,
            norm=(raw - min_raw) / span,
        )
        for sid, raw in raw_by_id.items()
        if raw > 0.0
    ]
    hits.sort(key=lambda h: h.raw, reverse=True)
    if top_k:
        hits = hits[:top_k]
    return hits
