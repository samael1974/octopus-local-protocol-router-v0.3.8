"""Suggerimento U.O./uffici da Atto Aziendale, separato dal Titolario.

Il classificatore principale resta agganciato al Titolario 581/2026. Questo
modulo legge invece l'Atto Aziendale e gli alias organizzativi come secondo
livello sostituibile: quando arrivera' il nuovo Atto bastera' aggiornare i
path in configurazione.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from knowledge_loader import AliasRecord, StrutturaRecord, parse_alias_keyword, parse_atto_aziendale
from utils import get_logger, load_app_settings, normalize_text, project_path

LOG = get_logger()

_WORD_CACHE: dict[str, re.Pattern[str]] = {}
_STOPWORDS = {
    "della", "delle", "degli", "dello", "alla", "alle", "agli", "allo",
    "nelle", "negli", "nella", "dalla", "dalle", "dagli", "dallo", "con",
    "per", "del", "dei", "dal", "sul", "sui", "sua", "suo", "sue", "suoi",
    "che", "non", "sono", "come", "anche", "presso", "ufficio", "unita",
    "operativa", "servizio", "servizi", "azienda", "aziendale", "aziendali",
}
_GENERIC_TERMS = {
    "gestione",
    "documentazione",
    "attivita",
    "verifica",
    "comunicazione",
    "supporto",
    "procedura",
    "personale",
    "informazione",
    "utenti",
}

_ACCOUNTING_PAYMENT_TERMS = (
    "liquidazione",
    "liquidazione fatture",
    "ciclo passivo",
    "pagamento fattura",
    "stato della liquidazione",
    "fatturazione passiva",
)

_ELEVATOR_TERMS = (
    "ascensore",
    "ascensori",
    "elevatore",
    "montacarichi",
    "impianto elevatore",
)

_ELEVATOR_CONTEXT_TERMS = (
    "fuori servizio",
    "guasto",
    "malfunzionamento",
    "ripristino",
    "verifica tecnica",
    "manutenzione",
    "impianto",
    "ridotta mobilita",
    "accessibilita",
)

_IT_CONTEXT_TERMS = (
    "software",
    "computer",
    "pc",
    "rete",
    "applicativo",
    "server",
    "fse",
    "credenziali",
    "stampante",
    "workstation",
    "postazione informatica",
)

_CLINICAL_RISK_TERMS = (
    "evento avverso",
    "danno a paziente",
    "caduta",
    "caduta paziente",
    "near miss",
    "rischio clinico",
    "dispositivo medico",
    "errore sanitario",
    "reclamo sanitario",
)

_IMMEDIATE_SAFETY_TERMS = (
    "pericolo",
    "caduta",
    "persone bloccate",
    "evacuazione",
    "incidente",
    "sicurezza non garantita",
)

_TENDER_TERMS = (
    "procedura di gara",
    "gara aziendale",
    "criteri di aggiudicazione",
    "disciplinare",
    "capitolato",
    "offerta economica",
    "offerta tecnica",
    "operatore economico",
    "documentazione amministrativa",
    "fornitura",
    "appalto",
    "chiarimenti di gara",
)

_SIAN_FOOD_TERMS = (
    "mensa scolastica",
    "ristorazione collettiva",
    "tossinfezione",
    "disturbi gastrointestinali",
    "alimenti",
    "sopralluogo",
    "campionamenti",
    "gestore mensa",
    "sicurezza alimentare",
)

_HR_MOBILITY_TERMS = (
    "mobilita interna del personale",
    "mobilita esterna del personale",
    "domande di mobilita",
    "personale tra diverse sedi",
    "sedi aziendali",
)

_MEDICO_LEGAL_TERMS = (
    "certificazione medico legale",
    "certificato medico legale",
    "medico legale",
    "duplicato certificazione",
)

_SANITARY_WASTE_TERMS = (
    "rifiuti sanitari",
    "contenitori per rifiuti",
    "stoccaggio",
    "smaltimento",
    "area non idonea",
)


@dataclass(frozen=True)
class _OrgUnit:
    denominazione: str
    tipologia: str
    linea_organizzativa: str
    funzioni: str
    email: str
    parole_chiave: tuple[str, ...]
    note_instradamento: str
    priorita_base: str
    motivazione_base: str
    fonte: str
    aliases: tuple[str, ...] = field(default_factory=tuple)
    corpus_tokens: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class _OrgIndex:
    units: tuple[_OrgUnit, ...]
    idf: dict[str, float]


def _word_pattern(term_norm: str) -> re.Pattern[str]:
    pattern = _WORD_CACHE.get(term_norm)
    if pattern is None:
        pattern = re.compile(r"(?<!\w)" + re.escape(term_norm) + r"(?!\w)")
        _WORD_CACHE[term_norm] = pattern
    return pattern


def _contains_term(text_norm: str, term: str) -> bool:
    term_norm = normalize_text(term)
    if not term_norm:
        return False
    if _word_pattern(term_norm).search(text_norm) is not None:
        return True
    return _contains_term_by_tokens(text_norm, term_norm)


def _split_terms(raw: str) -> list[str]:
    terms: list[str] = []
    for chunk in (raw or "").replace(",", ";").split(";"):
        term = chunk.strip()
        if term:
            terms.append(term)
    return terms


def _tokens(text: str) -> set[str]:
    out = set()
    for token in normalize_text(text).split():
        if len(token) >= 4 and token not in _STOPWORDS:
            out.add(token)
    return out


def _token_family_match(a: str, b: str) -> bool:
    if a == b:
        return True
    if len(a) < 6 or len(b) < 6:
        return False
    return a.startswith(b[:6]) or b.startswith(a[:6])


def _contains_term_by_tokens(text_norm: str, term_norm: str) -> bool:
    term_tokens = [t for t in term_norm.split() if len(t) >= 4 and t not in _STOPWORDS]
    if not term_tokens:
        return False
    text_tokens = [t for t in text_norm.split() if len(t) >= 4 and t not in _STOPWORDS]
    return all(any(_token_family_match(term_token, text_token) for text_token in text_tokens)
               for term_token in term_tokens)


def _contains_any_term(text_norm: str, terms: tuple[str, ...]) -> bool:
    return any(_contains_term(text_norm, term) for term in terms)


def _token_signature(name: str) -> set[str]:
    return {t for t in _tokens(name) if t not in {"uoc", "uos", "uosd", "ufficio"}}


def _match_alias_to_unit(alias: AliasRecord, units: list[StrutturaRecord]) -> int | None:
    target = normalize_text(alias.struttura_nome)
    unit_norms = [normalize_text(u.denominazione) for u in units]
    for i, name in enumerate(unit_norms):
        if target == name:
            return i
    for i, name in enumerate(unit_norms):
        if target and (target in name or name in target):
            return i
    target_sig = _token_signature(alias.struttura_nome)
    best_i = None
    best_overlap = 0
    for i, unit in enumerate(units):
        sig = _token_signature(unit.denominazione)
        common = target_sig & sig
        if len(common) >= 2 and len(common) > best_overlap:
            best_i = i
            best_overlap = len(common)
    return best_i


def _settings() -> dict[str, Any]:
    raw = load_app_settings().get("organizational_routing", {})
    return {
        "enabled": bool(raw.get("enabled", True)),
        "atto_aziendale_file": raw.get(
            "atto_aziendale_file",
            "knowledge/AttoAziendale_ULSS9_database_grezzo_V3_4.md",
        ),
        "alias_keyword_file": raw.get(
            "alias_keyword_file",
            "knowledge/ALIAS_KEYWORD_SEMANTICO.md",
        ),
        "min_score": int(raw.get("min_score", 35)),
        "max_units": int(raw.get("max_units", 3)),
        "source_note": raw.get(
            "source_note",
            "Atto Aziendale disponibile in knowledge; da aggiornare al nuovo Atto.",
        ),
    }


@lru_cache(maxsize=4)
def _load_index_cached(
    atto_path_s: str,
    alias_path_s: str,
    atto_mtime: float,
    alias_mtime: float,
) -> _OrgIndex:
    atto_path = Path(atto_path_s)
    alias_path = Path(alias_path_s)
    records = parse_atto_aziendale(atto_path)
    aliases = parse_alias_keyword(alias_path)
    alias_by_idx: dict[int, list[str]] = {}
    for alias in aliases:
        idx = _match_alias_to_unit(alias, records)
        if idx is None:
            continue
        alias_by_idx.setdefault(idx, []).extend([alias.keyword, *_split_terms(alias.sinonimi_raw)])

    units: list[_OrgUnit] = []
    df: dict[str, int] = {}
    for i, record in enumerate(records):
        keywords = tuple(_split_terms(record.parole_chiave_raw))
        aliases_for_unit = tuple(dict.fromkeys(t for t in alias_by_idx.get(i, []) if t))
        corpus = " ".join(
            [
                record.denominazione,
                record.tipologia,
                record.linea_organizzativa,
                record.funzioni,
                record.parole_chiave_raw,
                record.note_instradamento,
                " ".join(aliases_for_unit),
            ]
        )
        toks = tuple(sorted(_tokens(corpus)))
        for token in set(toks):
            df[token] = df.get(token, 0) + 1
        units.append(
            _OrgUnit(
                denominazione=record.denominazione,
                tipologia=record.tipologia,
                linea_organizzativa=record.linea_organizzativa,
                funzioni=record.funzioni,
                email=record.email,
                parole_chiave=keywords,
                note_instradamento=record.note_instradamento,
                priorita_base=record.priorita_base,
                motivazione_base=record.motivazione_base,
                fonte=record.fonte,
                aliases=aliases_for_unit,
                corpus_tokens=toks,
            )
        )

    n_docs = max(len(units), 1)
    idf = {token: math.log(1 + (n_docs - freq + 0.5) / (freq + 0.5)) for token, freq in df.items()}
    LOG.info("Routing U.O.: indicizzate %d strutture organizzative", len(units))
    return _OrgIndex(units=tuple(units), idf=idf)


def _load_index() -> _OrgIndex | None:
    cfg = _settings()
    if not cfg["enabled"]:
        return None
    atto_path = project_path(cfg["atto_aziendale_file"])
    alias_path = project_path(cfg["alias_keyword_file"])
    if not atto_path.exists() or not alias_path.exists():
        LOG.warning("Routing U.O. non disponibile: file Atto/Alias mancanti.")
        return None
    return _load_index_cached(
        str(atto_path),
        str(alias_path),
        atto_path.stat().st_mtime,
        alias_path.stat().st_mtime,
    )


def suggest_organizational_units(text: str, *, max_units: int | None = None) -> list[dict[str, Any]]:
    """Restituisce le U.O./uffici piu pertinenti per il testo."""
    text_norm = normalize_text(text)
    if not text_norm:
        return []
    cfg = _settings()
    idx = _load_index()
    if idx is None:
        return []
    limit = max_units if max_units is not None else cfg["max_units"]
    min_score = cfg["min_score"]
    query_tokens = _tokens(text)
    rows: list[tuple[int, float, _OrgUnit, list[str], list[str]]] = []

    for unit in idx.units:
        matched_terms: list[str] = []
        for term in (*unit.parole_chiave, *unit.aliases):
            term_norm = normalize_text(term)
            if len(term_norm) < 4 or term_norm in _GENERIC_TERMS:
                continue
            if _contains_term(text_norm, term):
                matched_terms.append(term)
        matched_terms = list(dict.fromkeys(matched_terms))
        token_common = query_tokens & set(unit.corpus_tokens)
        semantic_raw = sum(idx.idf.get(t, 0.0) for t in token_common)
        lexical_score = min(65, len(matched_terms) * 11)
        semantic_score = min(35, int(round(semantic_raw * 2.2)))
        denom_bonus = 18 if _contains_term(text_norm, unit.denominazione) else 0
        score = min(100, lexical_score + semantic_score + denom_bonus)
        unit_norm = normalize_text(unit.denominazione)
        has_elevator = _contains_any_term(text_norm, _ELEVATOR_TERMS) and _contains_any_term(
            text_norm, _ELEVATOR_CONTEXT_TERMS
        )
        has_it_context = _contains_any_term(text_norm, _IT_CONTEXT_TERMS)
        has_clinical_risk = _contains_any_term(text_norm, _CLINICAL_RISK_TERMS)
        has_immediate_safety = _contains_any_term(text_norm, _IMMEDIATE_SAFETY_TERMS)
        has_tender = _contains_any_term(
            text_norm,
            tuple(term for term in _TENDER_TERMS if term != "fornitura"),
        )
        has_sian_food = _contains_any_term(text_norm, _SIAN_FOOD_TERMS)
        has_hr_mobility = _contains_any_term(text_norm, _HR_MOBILITY_TERMS)
        has_medico_legal = _contains_any_term(text_norm, _MEDICO_LEGAL_TERMS)
        has_sanitary_waste = _contains_any_term(text_norm, _SANITARY_WASTE_TERMS)

        if has_elevator and "servizi tecnici" in unit_norm:
            score = min(100, score + 60)
            matched_terms = list(dict.fromkeys([*matched_terms, "ascensore", "verifica tecnica"]))
        if has_elevator and "sistemi informativi" in unit_norm and not has_it_context:
            score = max(0, score - 55)
        if has_elevator and "risk management" in unit_norm and not has_clinical_risk:
            score = max(0, score - 55)
        if has_elevator and "prevenzione e protezione" in unit_norm and not has_immediate_safety:
            score = max(0, score - 35)
        if has_tender and "provveditorato" in unit_norm:
            score = min(100, score + 50)
            matched_terms = list(dict.fromkeys([*matched_terms, "procedura di gara", "appalti"]))
        if (
            "provveditorato" in unit_norm
            and _contains_any_term(text_norm, _ACCOUNTING_PAYMENT_TERMS)
            and not has_tender
        ):
            score = max(0, score - 25)
        if has_sian_food and ("sian" in unit_norm or "alimenti" in unit_norm):
            score = min(100, score + 60)
            matched_terms = list(dict.fromkeys([*matched_terms, "mensa scolastica", "sicurezza alimentare"]))
        if has_hr_mobility and "gestione risorse umane" in unit_norm:
            score = min(100, score + 65)
            matched_terms = list(dict.fromkeys([*matched_terms, "mobilita interna del personale"]))
        if has_hr_mobility and "provveditorato" in unit_norm:
            score = max(0, score - 40)
        if has_medico_legal and "medicina legale" in unit_norm:
            score = min(100, score + 70)
            matched_terms = list(dict.fromkeys([*matched_terms, "certificazione medico-legale"]))
        if has_medico_legal and "protocollo" in unit_norm:
            score = max(0, score - 25)
        if has_sanitary_waste and "servizi tecnici" in unit_norm:
            score = min(100, score + 85)
            matched_terms = list(dict.fromkeys([*matched_terms, "rifiuti sanitari", "smaltimento"]))
        if has_sanitary_waste and "prevenzione e protezione" in unit_norm and not has_immediate_safety:
            score = max(0, score - 20)
        if has_sanitary_waste and (
            "professioni sanitarie" in unit_norm or "risk management" in unit_norm
        ):
            score = max(0, score - 45)
        if (
            "contabilita" in normalize_text(unit.denominazione)
            and _contains_any_term(text_norm, _ACCOUNTING_PAYMENT_TERMS)
        ):
            score = min(100, score + 45)
            matched_terms = list(dict.fromkeys([*matched_terms, "fattura", "ciclo passivo"]))
        if score >= min_score:
            rows.append((score, semantic_raw, unit, matched_terms, sorted(token_common)))

    rows.sort(key=lambda item: (item[0], item[1], len(item[3])), reverse=True)
    out: list[dict[str, Any]] = []
    seen = set()
    for score, _semantic_raw, unit, matched_terms, token_common in rows:
        if unit.denominazione in seen:
            continue
        seen.add(unit.denominazione)
        evidence = matched_terms[:8] or token_common[:8]
        out.append(
            {
                "unita": unit.denominazione,
                "tipologia": unit.tipologia,
                "email": unit.email,
                "score": int(score),
                "motivo": "Segnali organizzativi: " + ", ".join(evidence),
                "fonte": unit.fonte,
                "linea_organizzativa": unit.linea_organizzativa,
                "note": unit.note_instradamento[:300],
                "source_note": cfg["source_note"],
            }
        )
        if len(out) >= limit:
            break
    return out
