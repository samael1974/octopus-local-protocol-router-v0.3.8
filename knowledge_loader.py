"""Parser dei due file di knowledge in formato Markdown.

1) AttoAziendale_ULSS9_database_grezzo.V3.4.md
   Un'unica tabella markdown con 12 colonne. Alcuni record si estendono su
   piu' righe perche' i campi (es. email, fonti) vengono "spezzati": la riga
   di continuazione ha la prima colonna vuota e contiene solo i pezzi
   aggiuntivi. Il parser unisce queste righe nel record principale.

2) ALIAS_KEYWORD_SEMANTICO.md
   Sezioni "# STRUTTURA: <nome>" seguite da blocchi "## Keyword: <kw>" con
   bullet "- Sinonimi e varianti:" e "- Contesto operativo:".

Entrambi i file vengono caricati in SQLite (tabelle knowledge_structures /
knowledge_aliases) e indicizzati con FTS5 (se disponibile).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from database import clear_knowledge, connect, init_db
from utils import get_logger, load_app_settings, normalize_text, project_path

LOG = get_logger()


# ---------------------------------------------------------------------------
# Modelli intermedi
# ---------------------------------------------------------------------------

@dataclass
class StrutturaRecord:
    denominazione: str = ""
    tipologia: str = ""
    linea_organizzativa: str = ""
    funzioni: str = ""
    sede: str = ""
    email: str = ""
    parole_chiave_raw: str = ""
    note_instradamento: str = ""
    priorita_base: str = ""
    motivazione_base: str = ""
    analisi_strategica: str = ""
    fonte: str = ""

    def merge_continuation(self, cells: list[str]) -> None:
        """Appende i contenuti non vuoti di una riga di continuazione."""
        fields_order = [
            "denominazione", "tipologia", "linea_organizzativa", "funzioni",
            "sede", "email", "parole_chiave_raw", "note_instradamento",
            "priorita_base", "motivazione_base", "analisi_strategica", "fonte",
        ]
        for i, name in enumerate(fields_order):
            if i >= len(cells):
                break
            extra = cells[i].strip()
            if not extra:
                continue
            current = getattr(self, name)
            if extra in current:
                continue
            sep = "\n" if current else ""
            setattr(self, name, current + sep + extra)


@dataclass
class AliasRecord:
    struttura_nome: str
    keyword: str
    sinonimi_raw: str
    contesto: str
    fonte_cap: str = ""
    fonte_pag: str = ""
    verificare: bool = False


# ---------------------------------------------------------------------------
# Parser Atto Aziendale (tabella markdown)
# ---------------------------------------------------------------------------

_TABLE_DIVIDER_RE = re.compile(r"^\|[\s:|-]+\|$")


def _split_md_row(line: str) -> list[str]:
    """Spezza una riga markdown del tipo | a | b | c | in [a, b, c]."""
    stripped = line.strip()
    if not stripped.startswith("|") or not stripped.endswith("|"):
        return []
    inner = stripped[1:-1]
    return [c.strip() for c in inner.split("|")]


def parse_atto_aziendale(path: str | Path) -> list[StrutturaRecord]:
    """Parsa il file markdown dell'Atto in una lista di StrutturaRecord.

    Strategia:
    - scarta righe non tabellari, divider di intestazione (es. |---:|:---|)
    - identifica la prima riga di header (12 colonne: prima cella "Denominazione...")
    - per ogni successiva riga tabellare:
        * se la prima cella e' non vuota -> nuovo record
        * altrimenti -> continuazione del record corrente (merge)
    - scarta record con denominazione vuota dopo il consolidamento.
    """
    p = Path(path)
    records: list[StrutturaRecord] = []
    current: StrutturaRecord | None = None
    header_seen = False
    header_continuation = False  # alcune tabelle hanno header su 2 righe (es. "Tipologia" sotto Descrizione)

    with p.open("r", encoding="utf-8") as f:
        for raw in f:
            line = raw.rstrip("\n")
            if not line.startswith("|"):
                continue
            if _TABLE_DIVIDER_RE.match(line):
                header_seen = True
                header_continuation = False
                continue
            cells = _split_md_row(line)
            if not cells:
                continue
            if not header_seen:
                # prima riga di header (intestazione testuale)
                if "Denominazione" in cells[0]:
                    header_continuation = True
                    continue
                if header_continuation:
                    # seconda riga di intestazione ("Tipologia" sotto Descrizione)
                    continue
                continue
            first = cells[0].strip()
            if first:
                # nuovo record
                if current and current.denominazione:
                    records.append(current)
                current = StrutturaRecord()
                current.merge_continuation(cells)
            else:
                # continuazione
                if current is None:
                    current = StrutturaRecord()
                current.merge_continuation(cells)
        if current and current.denominazione:
            records.append(current)

    LOG.info("Atto Aziendale: estratte %d strutture da %s", len(records), p.name)
    return records


# ---------------------------------------------------------------------------
# Parser Alias Keyword (sezioni # STRUTTURA / ## Keyword)
# ---------------------------------------------------------------------------

_STRUTTURA_RE = re.compile(r"^#\s+STRUTTURA:\s*(.+?)\s*$")
_KEYWORD_RE = re.compile(r"^##\s+Keyword:\s*(.+?)\s*$")
_SINONIMI_RE = re.compile(r"^-\s*Sinonimi e varianti:\s*(.+?)\s*$", re.IGNORECASE)
_CONTESTO_RE = re.compile(r"^-\s*Contesto operativo:\s*(.+?)\s*$", re.IGNORECASE)
_CAP_PAG_RE = re.compile(r"cap\.?\s*([\d\.]+)[^p]*p\.?\s*([\d\-]+)", re.IGNORECASE)
_VERIFICARE_RE = re.compile(r"\bverificare\b", re.IGNORECASE)


def parse_alias_keyword(path: str | Path) -> list[AliasRecord]:
    """Parsa il file ALIAS_KEYWORD_SEMANTICO.md.

    Stato finito semplice: per riga decide se aprire una nuova struttura,
    aprire una nuova keyword, oppure aggiungere sinonimi/contesto a quella corrente.
    """
    p = Path(path)
    out: list[AliasRecord] = []
    current_struttura: str | None = None
    current_keyword: str | None = None
    current_sinonimi: str = ""
    current_contesto: str = ""

    def _flush() -> None:
        nonlocal current_keyword, current_sinonimi, current_contesto
        if current_struttura and current_keyword:
            cap, pag = "", ""
            m = _CAP_PAG_RE.search(current_contesto or "")
            if m:
                cap, pag = m.group(1), m.group(2)
            out.append(AliasRecord(
                struttura_nome=current_struttura,
                keyword=current_keyword,
                sinonimi_raw=current_sinonimi,
                contesto=current_contesto,
                fonte_cap=cap,
                fonte_pag=pag,
                verificare=bool(_VERIFICARE_RE.search(current_contesto or "")),
            ))
        current_keyword = None
        current_sinonimi = ""
        current_contesto = ""

    with p.open("r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            m_s = _STRUTTURA_RE.match(line)
            if m_s:
                _flush()
                current_struttura = m_s.group(1).strip()
                continue
            m_k = _KEYWORD_RE.match(line)
            if m_k:
                _flush()
                current_keyword = m_k.group(1).strip()
                continue
            m_sin = _SINONIMI_RE.match(line)
            if m_sin:
                current_sinonimi = m_sin.group(1).strip()
                continue
            m_ctx = _CONTESTO_RE.match(line)
            if m_ctx:
                current_contesto = m_ctx.group(1).strip()
                continue
        _flush()

    LOG.info("Alias Keyword: estratte %d associazioni keyword da %s", len(out), p.name)
    return out


# ---------------------------------------------------------------------------
# Caricamento in DB
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Deduplicazione strutture
# ---------------------------------------------------------------------------

_STOPWORDS_DEDUP = {"di", "della", "delle", "del", "dei", "degli", "e", "ed",
                    "la", "le", "il", "lo", "gli", "in", "negli", "nella",
                    "servizio", "servizi"}


def _token_signature(denominazione: str) -> frozenset[str]:
    """Token significativi della denominazione (per confronto duplicati)."""
    toks = set(normalize_text(denominazione).split())
    return frozenset(t for t in toks if t not in _STOPWORDS_DEDUP and len(t) > 1)


def _merge_records(keep: StrutturaRecord, other: StrutturaRecord) -> None:
    """Integra in `keep` i campi non vuoti di `other` (senza duplicare testo)."""
    for name in ("tipologia", "linea_organizzativa", "funzioni", "sede", "email",
                 "parole_chiave_raw", "note_instradamento", "priorita_base",
                 "motivazione_base", "analisi_strategica", "fonte"):
        cur = getattr(keep, name)
        extra = getattr(other, name)
        if extra and extra not in cur:
            setattr(keep, name, (cur + "\n" + extra) if cur else extra)


def _dedup_strutture(strutture: list[StrutturaRecord]) -> list[StrutturaRecord]:
    """Unifica strutture duplicate presenti nell'Atto con nomi varianti.

    Fix v0.3: il file V3.4 (e l'Excel sorgente) contengono 6 doppioni (es.
    "UOC SISP (Servizio Igiene e Sanità Pubblica)" e "UOC Servizio di Igiene
    e Sanità Pubblica (SISP)"; "UOSD Direzione Amministrativa Dipartimento di
    Prevenzione" compare due volte identica). Senza dedup il segnale keyword
    si spezza su due record e lo score crolla.

    Criteri prudenti — due record sono lo stesso ufficio SOLO se:
    1. la firma-token di uno è sottoinsieme dell'altra,
    2. condividono almeno 2 token significativi,
    3. hanno lo STESSO prefisso di tipologia (uoc/uos/uosd/ufficio/...).
       Il criterio 3 evita falsi positivi come "UOC Affari Generali" assorbita
       da "Ufficio Protocollo (in UOC Affari Generali)": strutture distinte.
    Vince il record con denominazione più lunga (più descrittiva); i campi
    vuoti vengono integrati dall'altro.
    """
    def _prefix(denominazione: str) -> str:
        toks = normalize_text(denominazione).split()
        return toks[0] if toks else ""

    out: list[StrutturaRecord] = []
    for rec in strutture:
        sig = _token_signature(rec.denominazione)
        merged = False
        for kept in out:
            if _prefix(rec.denominazione) != _prefix(kept.denominazione):
                continue
            ksig = _token_signature(kept.denominazione)
            common = sig & ksig
            if len(common) >= 2 and (sig <= ksig or ksig <= sig):
                # stesso ufficio: tieni la denominazione più descrittiva
                if len(rec.denominazione) > len(kept.denominazione):
                    _merge_records(rec, kept)
                    out[out.index(kept)] = rec
                else:
                    _merge_records(kept, rec)
                LOG.info("Dedup struttura: '%s' unificata", rec.denominazione[:60])
                merged = True
                break
        if not merged:
            out.append(rec)
    if len(out) != len(strutture):
        LOG.info("Dedup: %d strutture -> %d univoche", len(strutture), len(out))
    return out


def load_knowledge_into_db(reset: bool = True) -> dict[str, int]:
    """Pipeline completa: parse + insert + (FTS5 popolato via trigger).

    Restituisce un dizionario di stats per la dashboard.
    """
    init_db()
    settings = load_app_settings()
    atto_path = project_path(settings["paths"]["atto_aziendale_file"])
    alias_path = project_path(settings["paths"]["alias_keyword_file"])

    if not atto_path.exists():
        raise FileNotFoundError(f"Atto Aziendale non trovato: {atto_path}")
    if not alias_path.exists():
        raise FileNotFoundError(f"Alias Keyword non trovato: {alias_path}")

    strutture = parse_atto_aziendale(atto_path)
    # v0.3.9: in modalita' titolario il dedup va disattivato (fonderebbe titoli
    # distinti con denominazioni simili, es. VI.7/VI.8/VI.9). Flag in config.
    if load_app_settings().get("matching", {}).get("dedup_structures", True):
        strutture = _dedup_strutture(strutture)
    aliases = parse_alias_keyword(alias_path)

    # mappa denominazione_norm -> struttura_id
    inserted_struct = 0
    inserted_alias = 0
    with connect() as conn:
        if reset:
            clear_knowledge(conn)
        denom_to_id: dict[str, int] = {}
        for s in strutture:
            denom_norm = normalize_text(s.denominazione)
            cur = conn.execute(
                """INSERT INTO knowledge_structures
                   (denominazione, tipologia, linea_organizzativa, funzioni, sede,
                    email, parole_chiave_raw, note_instradamento, priorita_base,
                    motivazione_base, analisi_strategica, fonte,
                    denominazione_norm, source_file)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    s.denominazione, s.tipologia, s.linea_organizzativa, s.funzioni,
                    s.sede, s.email, s.parole_chiave_raw, s.note_instradamento,
                    s.priorita_base, s.motivazione_base, s.analisi_strategica,
                    s.fonte, denom_norm, atto_path.name,
                ),
            )
            denom_to_id[denom_norm] = cur.lastrowid
            inserted_struct += 1

        for a in aliases:
            # Lega l'alias a una struttura dell'Atto:
            # 1) match esatto su denominazione normalizzata;
            # 2) substring (gestisce abbreviazioni tipo "U.O.C." vs "UOC");
            # 3) firma-token (fix v0.3): i nomi nel file ALIAS sono spesso
            #    permutazioni di quelli dell'Atto ("UOC SIAN – Servizio Igiene…"
            #    vs "UOC Servizio Igiene… (SIAN)"). Confronto per insieme di
            #    token significativi: vince il candidato con overlap massimo,
            #    richiesti >=2 token in comune e relazione di sottoinsieme.
            target_norm = normalize_text(a.struttura_nome)
            struttura_id = denom_to_id.get(target_norm)
            if struttura_id is None:
                for k, v in denom_to_id.items():
                    if target_norm and (target_norm in k or k in target_norm):
                        struttura_id = v
                        break
            if struttura_id is None:
                tsig = _token_signature(a.struttura_nome)
                best_id, best_overlap = None, 0
                for k, v in denom_to_id.items():
                    ksig = frozenset(t for t in k.split()
                                     if t not in _STOPWORDS_DEDUP and len(t) > 1)
                    common = tsig & ksig
                    if len(common) >= 2 and (tsig <= ksig or ksig <= tsig) \
                            and len(common) > best_overlap:
                        best_id, best_overlap = v, len(common)
                struttura_id = best_id
            conn.execute(
                """INSERT INTO knowledge_aliases
                   (struttura_id, struttura_nome, keyword, keyword_norm,
                    sinonimi_raw, contesto, fonte_cap, fonte_pag, verificare, source_file)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    struttura_id, a.struttura_nome, a.keyword, normalize_text(a.keyword),
                    a.sinonimi_raw, a.contesto, a.fonte_cap, a.fonte_pag,
                    1 if a.verificare else 0, alias_path.name,
                ),
            )
            inserted_alias += 1

    stats = {"strutture": inserted_struct, "aliases": inserted_alias}
    LOG.info("Knowledge caricata: %s", stats)
    return stats


def knowledge_status() -> dict[str, int | str]:
    """Restituisce numero strutture/alias attualmente in DB (per dashboard)."""
    init_db()
    with connect() as conn:
        n_struct = conn.execute("SELECT COUNT(*) FROM knowledge_structures").fetchone()[0]
        n_alias = conn.execute("SELECT COUNT(*) FROM knowledge_aliases").fetchone()[0]
        last = conn.execute(
            "SELECT MAX(loaded_at) FROM knowledge_structures"
        ).fetchone()[0] or ""
    return {"strutture": n_struct, "aliases": n_alias, "last_loaded": last}


def list_strutture(conn) -> list[str]:
    rows = conn.execute("SELECT denominazione FROM knowledge_structures ORDER BY denominazione").fetchall()
    return [r[0] for r in rows]


if __name__ == "__main__":  # esecuzione diretta = ricarica completa
    stats = load_knowledge_into_db(reset=True)
    print(f"Caricate {stats['strutture']} strutture e {stats['aliases']} alias.")
