"""Classificatore: aggrega gli hit keyword per struttura, calcola lo score
0-100, propone l'ufficio principale, eventuale co-routing e alternative.

Regola d'oro: l'Atto Aziendale prevale sempre sull'inferenza generica.
v0.3.2: aggiunto recupero semantico (BM25/embeddings) come componente di score
e come fallback quando il segnale lessicale e' assente.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from typing import Any

from database import connect
from keyword_engine import KeywordHit, extract_keywords, hits_by_struttura, _open_conn
from priority_engine import compute_priority
from semantic_engine import semantic_rank
from organizational_router import suggest_organizational_units
from utils import (get_logger, load_app_settings, load_cooccurrence_rules,
                   load_scoring_rules, normalize_text)

LOG = get_logger()


@dataclass
class StrutturaScore:
    struttura_id: int | None
    denominazione: str
    tipologia: str
    email: str
    funzioni: str
    fonte: str
    priorita_base: str
    motivazione_atto: str
    score: int = 0
    raw_score: int = 0
    hits: list[KeywordHit] = field(default_factory=list)
    breakdown: dict[str, int] = field(default_factory=dict)


def _load_struttura(conn: sqlite3.Connection, struttura_id: int | None) -> dict | None:
    if struttura_id is None:
        return None
    r = conn.execute(
        """SELECT id, denominazione, tipologia, linea_organizzativa, funzioni,
                  sede, email, parole_chiave_raw, note_instradamento,
                  priorita_base, motivazione_base, analisi_strategica, fonte
             FROM knowledge_structures WHERE id = ?""",
        (struttura_id,),
    ).fetchone()
    return dict(r) if r else None


def _structure_ids_by_prefix(conn: sqlite3.Connection, prefix: str) -> set[int]:
    rows = conn.execute(
        "SELECT id FROM knowledge_structures WHERE denominazione LIKE ?",
        (f"{prefix}%",),
    ).fetchall()
    return {int(r["id"]) for r in rows}


def _contains_any(text_norm: str, terms: list[str] | tuple[str, ...]) -> bool:
    padded = f" {text_norm} "
    return any(f" {normalize_text(term)} " in padded for term in terms if normalize_text(term))


def _has_vi4_alienazione_signal(text_norm: str) -> bool:
    disposal_terms = (
        "alienazione",
        "vendita",
        "cessione",
        "dismissione",
        "dismissione patrimoniale",
        "trasferimento proprieta",
        "trasferimento proprieta aziendale",
    )
    real_estate_terms = (
        "bene immobile",
        "immobile",
        "immobile aziendale",
        "proprieta aziendale",
        "patrimonio immobiliare",
    )
    appraisal_terms = (
        "perizia di stima",
        "procedura di evidenza pubblica",
        "atti di vendita",
    )
    return (
        _contains_any(text_norm, disposal_terms)
        and _contains_any(text_norm, real_estate_terms)
    ) or (
        _contains_any(text_norm, appraisal_terms)
        and _contains_any(text_norm, real_estate_terms)
    )


def _has_technical_maintenance_signal(text_norm: str) -> bool:
    problem_terms = (
        "guasto",
        "malfunzionamento",
        "climatizzazione",
        "perdita acqua",
        "perdita d acqua",
        "quadro elettrico",
        "impianti elettrici",
        "temperatura elevata",
        "temperature elevate",
        "verifica tecnica",
        "intervento tecnico",
    )
    plant_terms = (
        "impianto",
        "impianti",
        "manutenzione",
        "ambulatori",
        "sede",
        "struttura aziendale",
    )
    return _contains_any(text_norm, problem_terms) and _contains_any(text_norm, plant_terms)


def _has_elevator_maintenance_signal(text_norm: str) -> bool:
    elevator_terms = (
        "ascensore",
        "ascensori",
        "elevatore",
        "montacarichi",
        "impianto elevatore",
    )
    maintenance_terms = (
        "fuori servizio",
        "guasto",
        "malfunzionamento",
        "ripristino",
        "manutenzione",
        "impianto",
        "locali",
        "area ambulatoriale",
        "accessibilita struttura",
        "accesso ai locali",
        "verifica tecnica",
        "ripristino funzionalita",
        "ridotta mobilita",
    )
    return _contains_any(text_norm, elevator_terms) and _contains_any(text_norm, maintenance_terms)


def _has_vehicle_inventory_signal(text_norm: str) -> bool:
    vehicle_terms = (
        "veicolo aziendale",
        "automezzo aziendale",
        "parco mezzi",
        "mezzo aziendale",
        "bene aziendale",
    )
    inventory_terms = (
        "inventario",
        "dismissione",
        "rottamazione",
        "demolizione",
        "cancellazione registri interni",
        "uscita dal parco mezzi",
    )
    return _contains_any(text_norm, vehicle_terms) and _contains_any(text_norm, inventory_terms)


def _has_procurement_tender_signal(text_norm: str) -> bool:
    tender_terms = (
        "procedura di gara",
        "gara aziendale",
        "criteri di aggiudicazione",
        "disciplinare",
        "capitolato",
        "offerta economica",
        "offerta tecnica",
        "operatore economico",
        "documentazione amministrativa",
        "appalto",
        "appalti",
        "chiarimenti di gara",
    )
    return _contains_any(text_norm, tender_terms) and _contains_any(
        text_norm, ("gara", "appalto", "disciplinare", "aggiudicazione", "offerta", "fornitura")
    )


def _has_food_safety_signal(text_norm: str) -> bool:
    food_terms = (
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
    return _contains_any(text_norm, food_terms) and _contains_any(
        text_norm, ("mensa", "alimenti", "ristorazione", "campionamenti", "tossinfezione")
    )


def _has_access_records_signal(text_norm: str) -> bool:
    strong_terms = (
        "accesso documentale",
        "accesso agli atti",
        "istanza di accesso",
        "accesso civico",
        "foia",
        "trasparenza",
        "pratica protocollata",
        "richiesta gia protocollata",
        "riscontro nei tempi",
        "ufficio assegnatario",
        "integrazione documentazione",
    )
    count = sum(1 for term in strong_terms if _contains_any(text_norm, (term,)))
    generic_count = sum(
        1
        for term in ("accesso", "istanza", "protocollo", "trasparenza", "foia", "accesso agli atti", "accesso civico")
        if _contains_any(text_norm, (term,))
    )
    return count >= 1 or generic_count >= 2


def _has_formazione_tirocinio_signal(text_norm: str) -> bool:
    training_terms = (
        "tirocinio",
        "tirocinio curricolare",
        "tirocinio formativo",
        "convenzione di tirocinio",
        "ente universitario",
    )
    return _contains_any(text_norm, training_terms) and _contains_any(
        text_norm, ("formazione", "universitario", "universitaria", "convenzione")
    )


def _has_sicurezza_dpi_signal(text_norm: str) -> bool:
    dpi_terms = (
        "dpi",
        "dispositivi di protezione individuale",
        "rischio biologico",
        "sicurezza operatori",
        "prevenzione e sicurezza",
    )
    return _contains_any(text_norm, dpi_terms)


def _has_comunicazione_screening_signal(text_norm: str) -> bool:
    return _contains_any(text_norm, ("campagna informativa", "materiale informativo", "canali istituzionali")) and _contains_any(
        text_norm, ("screening", "logo aziendale", "comunicazione", "pubblicazione")
    )


def _has_pagamento_fattura_signal(text_norm: str) -> bool:
    payment_terms = (
        "pagamento fattura",
        "mancato pagamento",
        "liquidazione",
        "ciclo passivo",
        "fatturazione passiva",
        "stato della liquidazione",
    )
    return _contains_any(text_norm, payment_terms)


def _has_privacy_email_visibility_signal(text_norm: str) -> bool:
    privacy_terms = (
        "destinatari visibili",
        "indirizzi email",
        "violazione della riservatezza",
        "privacy",
        "dpo",
    )
    return _contains_any(text_norm, privacy_terms) and _contains_any(
        text_norm, ("email", "destinatari", "riservatezza", "sicurezza informatica")
    )


def _has_personale_reclutamento_signal(text_norm: str) -> bool:
    """Atti di reclutamento/incarico = Titolo IV. v0.4 (stress test Albo 11/07/2026)."""
    strong = (
        "avviso pubblico", "avviso interno", "concorso pubblico", "selezione pubblica",
        "procedura selettiva", "assunzione", "assunzioni", "copertura di", "reclutamento",
        "mobilita volontaria", "incarico dirigenziale", "struttura semplice",
        "struttura complessa", "indizione avviso", "graduatoria concorsuale",
    )
    ctx = (
        "dirigente", "dirigenti", "personale", "posto", "posti", "profilo", "disciplina",
        "graduatoria", "titoli", "tempo determinato", "tempo indeterminato", "incarico",
        "fabbisogno",
    )
    return _contains_any(text_norm, strong) and _contains_any(text_norm, ctx)


def _has_cessazione_rapporto_signal(text_norm: str) -> bool:
    """Cessazioni/recessi = IV.11. Evita 'dimissione protetta' clinica."""
    return _contains_any(text_norm, (
        "risoluzione del rapporto di lavoro", "risoluzione rapporto di lavoro",
        "per recesso", "dimissioni volontarie", "cessazione dal servizio",
        "collocamento a riposo", "quiescenza", "conservazione del posto", "ape sociale",
    ))


def _has_smartworking_signal(text_norm: str) -> bool:
    return _contains_any(text_norm, ("lavoro agile", "smart working"))


def _has_contenzioso_signal(text_norm: str) -> bool:
    """Contenzioso/sinistri = Titolo III."""
    return _contains_any(text_norm, (
        "sinistro", "gsrc", "grsc", "cassazione", "transattiva", "costituzione in giudizio",
        "procedimento penale", "risarcimento", "696 bis", "281 undecies", "contenzioso",
        "rimborso spese legali", "ricorso ex art", "ricorso iscritto",
    ))


def _has_sinistro_signal(text_norm: str) -> bool:
    return _contains_any(text_norm, ("sinistro", "gsrc", "grsc", "transattiva", "risarcimento", "ctu", "ctp"))


def _has_farmaci_storage_signal(text_norm: str) -> bool:
    storage_terms = (
        "frigorifero",
        "temperature",
        "temperatura",
        "conservazione",
        "lotti",
        "quarantena",
        "tracciabilita",
        "tracciabilità",
        "deposito territoriale",
    )
    return _contains_any(text_norm, ("farmaci", "medicinali")) and _contains_any(text_norm, storage_terms)


def _has_protesica_ausili_signal(text_norm: str) -> bool:
    request_terms = (
        "ottenere",
        "sostituire",
        "sostituzione",
        "richiedono",
        "richiesta",
        "procedura",
    )
    assistive_terms = (
        "ausili",
        "protesi",
        "ortesi",
        "assistenza protesica",
        "autorizzazione protesica",
        "dispositivi assistivi",
    )
    return _contains_any(text_norm, assistive_terms) and _contains_any(text_norm, request_terms)


def _needs_manual_clarification(text_norm: str) -> bool:
    ambiguity = (
        "non e chiaro se",
        "non è chiaro se",
        "non e chiaro",
        "non è chiaro",
        "competenza principale non e chiara",
        "competenza principale non è chiara",
        "caso presenta possibile sovrapposizione",
    )
    clarification = (
        "evita un routing forzato",
        "evitare un routing forzato",
        "richiede chiarimenti",
        "chiarimenti mirati",
        "senza forzare",
    )
    return _contains_any(text_norm, ambiguity) and _contains_any(text_norm, clarification)


_ARCHIVE_STRONG_TERMS = (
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

_ARCHIVE_META_TERMS = (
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
)


def _archive_is_meta_only(text_norm: str) -> bool:
    return _contains_any(text_norm, _ARCHIVE_META_TERMS) and not _contains_any(text_norm, _ARCHIVE_STRONG_TERMS)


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
    "escluso",
    "esclusa",
    "esclusi",
    "escluse",
)


def _has_negated_topic(text_norm: str, topic_terms: tuple[str, ...], *, window: int = 170) -> bool:
    for term in topic_terms:
        term_norm = normalize_text(term)
        if not term_norm:
            continue
        start = text_norm.find(term_norm)
        while start >= 0:
            before = text_norm[max(0, start - window):start]
            if any(normalize_text(cue) in before for cue in _NEGATION_CUES):
                return True
            start = text_norm.find(term_norm, start + len(term_norm))
    return False


_MAINTENANCE_NEGATED_TERMS = (
    "manutenzione",
    "manutenzione ordinaria",
    "manutenzione straordinaria",
    "ristrutturazione",
    "restauro",
    "destinazione d uso",
    "destinazione d'uso",
)

_CLINICAL_EVENT_NEGATED_TERMS = (
    "eventi",
    "eventi avversi",
    "eventi clinici avversi",
    "evento avverso",
    "rischio clinico",
)


_GENERIC_CO_KEYWORDS = {
    "valutazione",
    "comunicazione",
    "documentazione",
    "pratica",
    "protocollo",
    "personale",
    "assistenza",
    "gestione",
    "disabilita",
    "disabilità",
    "dispositivi",
    "prevenzione",
    "operatori",
    "sicurezza",
}


def _allow_auto_co_routing(score: StrutturaScore, min_co: int) -> bool:
    if score.score < min_co or not score.hits:
        return False
    distinct = {normalize_text(h.keyword) for h in score.hits}
    if distinct and distinct.issubset(_GENERIC_CO_KEYWORDS):
        return False
    if len(distinct) <= 1 and distinct.intersection(_GENERIC_CO_KEYWORDS):
        return False
    return True


def _office_co_routing(text_norm: str, existing: set[str], max_items: int) -> list[dict[str, Any]]:
    """Co-routing organizzativo da Atto, indipendente dalla voce di titolario.

    In modalita' titolario il DB contiene le voci documentali, non tutte le
    strutture dell'Atto. Queste regole fanno emergere uffici complementari
    quando il testo contiene segnali sostanziali forti.
    """
    out: list[dict[str, Any]] = []

    def add(name: str, score: int, motivo: str, fonte: str) -> None:
        if len(out) >= max_items or name in existing:
            return
        out.append({
            "ufficio": name,
            "tipologia": "Co-routing organizzativo",
            "email": "",
            "score": score,
            "motivo": motivo,
            "fonte": fonte,
        })
        existing.add(name)

    legal_terms = (
        "risarcimento danni",
        "richiesta risarcitoria",
        "richieste risarcitorie",
        "diffida",
        "contenzioso",
        "responsabilita",
        "tutela legale",
        "messa in mora",
    )
    if _contains_any(text_norm, legal_terms):
        add(
            "Ufficio Legale",
            72,
            "Segnali di possibile profilo legale/risarcitorio da valutare in co-routing.",
            "Atto Aziendale: struttura in staff alla Direzione Generale.",
        )

    technical_terms = (
        "guasto",
        "malfunzionamento",
        "impianto",
        "impianti",
        "climatizzazione",
        "temperatura elevata",
        "verifica tecnica",
        "sede aziendale",
        "manutenzione tecnica",
        "area aperta al pubblico",
        "immobili aziendali",
        "impianti aziendali",
    )
    if _contains_any(text_norm, technical_terms):
        add(
            "UOC Servizi Tecnici e Patrimoniali",
            72,
            "Segnali tecnici su guasto, impianti o sede aziendale da valutare in co-routing.",
            "Atto Aziendale: Servizi Professionali Tecnico-Amministrativi.",
        )

    if _contains_any(text_norm, ("sito web", "accessibilita digitale", "servizi digitali", "pagine del sito")):
        add(
            "I.6 - Sistema informatico e telematico",
            72,
            "Aspetti tecnico-informatici del sito web o dei servizi digitali da valutare in co-routing.",
            "Titolario 581/2026: voce I.6 Sistema informatico e telematico.",
        )

    if _contains_any(text_norm, ("convenzione", "stipula convenzionale", "percorso autorizzativo")):
        add(
            "UOC Affari Generali",
            70,
            "Possibile profilo convenzionale/amministrativo da valutare in co-routing.",
            "Atto Aziendale: competenze generali amministrative e convenzionali.",
        )

    if _contains_any(text_norm, ("dpi", "dispositivi di protezione individuale")):
        add(
            "VI.6 - Acquisizione di beni sanitari",
            70,
            "Possibile profilo di approvvigionamento o disponibilita' DPI da valutare in co-routing.",
            "Titolario 581/2026: voce VI.6 Acquisizione di beni sanitari.",
        )

    return out


def _score_struttura(struttura: dict, hits: list[KeywordHit],
                     text_norm: str, weights: dict, bonus: dict, penalties: dict,
                     semantic_norm: float = 0.0) -> StrutturaScore:
    """Calcola lo score per una singola struttura.

    v0.3.2: `semantic_norm` (0..1) e' il contributo del motore semantico
    (BM25/embeddings), sommato come componente pesata. Recupera la struttura
    giusta anche quando il segnale lessicale e' debole o assente, senza
    scavalcare la regola "l'Atto prevale".
    """
    bd: dict[str, int] = {}
    score = 0

    n_exact = sum(1 for h in hits if h.source == "exact_keyword")
    n_alias = sum(1 for h in hits if h.source == "exact_alias")
    n_fuzzy = sum(1 for h in hits if h.source == "fuzzy")
    sim_component = 0
    if hits:
        sum_conf = sum(h.confidence for h in hits)
        max_sim = int(weights.get("keyword_alias_similarity", 40))
        sim_component = min(max_sim, int(round(sum_conf * 12)))
    bd["keyword_alias_similarity"] = sim_component
    score += sim_component

    # 1-bis) componente semantica (v0.3.2)
    if semantic_norm > 0:
        max_sem = int(weights.get("semantic_similarity", 35))
        sem_component = int(round(semantic_norm * max_sem))
        if sem_component:
            bd["semantic_similarity"] = sem_component
            score += sem_component

    funzioni_norm = normalize_text(struttura.get("funzioni", "") or "")
    funzioni_match = any(normalize_text(h.keyword) in funzioni_norm for h in hits)
    if funzioni_match:
        v = weights.get("atto_funzioni_match", 25)
        bd["atto_funzioni_match"] = v
        score += v

    lo_norm = normalize_text(struttura.get("linea_organizzativa", "") or "")
    if lo_norm and any(tok in text_norm for tok in lo_norm.split() if len(tok) > 4):
        v = weights.get("linea_organizzativa_match", 15)
        bd["linea_organizzativa_match"] = v
        score += v

    if (struttura.get("email") or "").strip():
        v = weights.get("email_recapito_presente", 10)
        bd["email_recapito_presente"] = v
        score += v

    if (struttura.get("fonte") or "").strip():
        v = weights.get("fonte_atto_presente", 10)
        bd["fonte_atto_presente"] = v
        score += v

    denom = struttura.get("denominazione", "") or ""
    denom_norm = normalize_text(denom)
    if denom_norm and denom_norm in text_norm:
        v = bonus.get("denominazione_letterale_nel_testo", 12)
        bd["denominazione_letterale_nel_testo"] = v
        score += v

    n_distinct = len({h.keyword for h in hits})
    if n_distinct >= 5:
        v = 15
        bd["multi_keyword_strong_bonus"] = v
        score += v
    elif n_distinct >= 3:
        v = 10
        bd["multi_keyword_bonus"] = v
        score += v
    elif n_distinct >= 2:
        v = 5
        bd["multi_keyword_bonus"] = v
        score += v

    if n_exact > 0:
        v = bonus.get("keyword_principale_match", 8)
        bd["keyword_principale_match"] = v
        score += v

    if n_fuzzy > n_exact + n_alias and hits:
        v = penalties.get("alias_marcato_verificare", -5)
        bd["alias_marcato_verificare"] = v
        score += v

    if len(hits) == 1 and hits[0].confidence < 0.9:
        v = weights.get("ambiguita_terminologica", -10)
        bd["ambiguita_terminologica"] = v
        score += v

    # Penalita "low signal" su singolo acronimo corto: NON si applica se c'e'
    # un forte segnale semantico corroborante (v0.3.2).
    if len(hits) == 1 and semantic_norm < 0.5:
        unique_keys = {h.keyword for h in hits}
        only_kw = next(iter(unique_keys))
        if len(only_kw) <= 4:
            v = -25
            bd["single_short_kw_penalty"] = v
            score += v
        elif len(only_kw) <= 7:
            v = -10
            bd["single_short_kw_penalty"] = v
            score += v

    raw_score = score  # non saturato: usato per il tie-break (#3)
    score = max(0, min(100, score))

    return StrutturaScore(
        struttura_id=struttura["id"],
        denominazione=struttura["denominazione"],
        tipologia=struttura.get("tipologia", ""),
        email=struttura.get("email", ""),
        funzioni=struttura.get("funzioni", ""),
        fonte=struttura.get("fonte", ""),
        priorita_base=struttura.get("priorita_base", ""),
        motivazione_atto=struttura.get("motivazione_base", ""),
        score=score,
        raw_score=raw_score,
        hits=hits,
        breakdown=bd,
    )


def classify(text: str, *, max_alternatives: int | None = None) -> dict[str, Any]:
    """Classifica un documento e restituisce il dizionario di output completo."""
    rules = load_scoring_rules()
    weights = rules.get("weights", {})
    bonus = rules.get("bonus", {})
    penalties = rules.get("penalties", {})
    thresholds = rules.get("thresholds", {})
    matching = load_app_settings().get("matching", {})
    min_score = int(matching.get("min_classification_score", 30))
    min_co = int(matching.get("min_co_routing_score", 45))
    max_co = int(matching.get("max_co_routing_offices", 2))
    if max_alternatives is None:
        max_alternatives = int(matching.get("max_alternatives", 3))

    sem_cfg = load_app_settings().get("semantic", {})
    sem_min_raw = float(sem_cfg.get("min_raw_score", 3.2))
    sem_fallback_norm = float(sem_cfg.get("fallback_min_norm", 0.55))
    sem_blend_norm = float(sem_cfg.get("blend_min_norm", 0.30))

    text_norm = normalize_text(text)
    if not text_norm:
        return _empty_result("Testo vuoto o non interpretabile.")

    if _needs_manual_clarification(text_norm):
        return _empty_result(
            "Caso generico o ambiguo: non emerge una voce di titolario sufficientemente determinata. "
            "Richiedere chiarimenti mirati prima di classificare."
        )

    conn = _open_conn()
    try:
        hits = extract_keywords(text, conn=conn)
        grouped = hits_by_struttura(hits)

        sem_norm_by_id: dict[int, float] = {}
        try:
            for sh in semantic_rank(text, conn=conn, top_k=8):
                if sh.raw >= sem_min_raw:
                    sem_norm_by_id[sh.struttura_id] = sh.norm
        except Exception as exc:
            LOG.warning("Recupero semantico non disponibile: %s", exc)

        candidate_ids: set[int] = {sid for sid in grouped if sid is not None}
        for sid, norm in sem_norm_by_id.items():
            if norm >= sem_blend_norm:
                candidate_ids.add(sid)

        if _archive_is_meta_only(text_norm):
            candidate_ids.difference_update(_structure_ids_by_prefix(conn, "I.8 - Archivio"))

        if _has_negated_topic(text_norm, _MAINTENANCE_NEGATED_TERMS):
            candidate_ids.difference_update(_structure_ids_by_prefix(conn, "VII.2 -"))
        if _has_negated_topic(text_norm, _CLINICAL_EVENT_NEGATED_TERMS):
            candidate_ids.difference_update(_structure_ids_by_prefix(conn, "I.18 -"))
            candidate_ids.difference_update(_structure_ids_by_prefix(conn, "VIII.14 -"))

        force_vi4 = _has_vi4_alienazione_signal(text_norm)
        if force_vi4:
            candidate_ids.update(_structure_ids_by_prefix(conn, "VI.4 -"))
        force_formazione_tirocinio = _has_formazione_tirocinio_signal(text_norm)
        if force_formazione_tirocinio:
            candidate_ids.update(_structure_ids_by_prefix(conn, "IV.14 -"))
        force_sicurezza_dpi = _has_sicurezza_dpi_signal(text_norm)
        if force_sicurezza_dpi:
            candidate_ids.update(_structure_ids_by_prefix(conn, "VII.3 -"))
        force_technical_maintenance = _has_technical_maintenance_signal(text_norm)
        if force_technical_maintenance:
            candidate_ids.update(_structure_ids_by_prefix(conn, "VII.2 -"))
        force_elevator_maintenance = _has_elevator_maintenance_signal(text_norm)
        if force_elevator_maintenance:
            candidate_ids.update(_structure_ids_by_prefix(conn, "VII.2 -"))
        force_vehicle_inventory = _has_vehicle_inventory_signal(text_norm)
        if force_vehicle_inventory:
            candidate_ids.update(_structure_ids_by_prefix(conn, "VI.11 -"))
        force_procurement_tender = _has_procurement_tender_signal(text_norm)
        if force_procurement_tender:
            candidate_ids.update(_structure_ids_by_prefix(conn, "VI.7 -"))
        force_comunicazione_screening = _has_comunicazione_screening_signal(text_norm)
        if force_comunicazione_screening:
            candidate_ids.update(_structure_ids_by_prefix(conn, "I.20 -"))
        force_pagamento_fattura = _has_pagamento_fattura_signal(text_norm)
        if force_pagamento_fattura:
            candidate_ids.update(_structure_ids_by_prefix(conn, "V.2 -"))
        force_food_safety = _has_food_safety_signal(text_norm)
        if force_food_safety:
            candidate_ids.update(_structure_ids_by_prefix(conn, "XII.12 -"))
            candidate_ids.update(_structure_ids_by_prefix(conn, "I.15 -"))
        force_access_records = _has_access_records_signal(text_norm)
        if force_access_records:
            candidate_ids.update(_structure_ids_by_prefix(conn, "I.9 -"))
        force_privacy_email = _has_privacy_email_visibility_signal(text_norm)
        if force_privacy_email:
            candidate_ids.update(_structure_ids_by_prefix(conn, "I.7 -"))
        force_farmaci_storage = _has_farmaci_storage_signal(text_norm)
        if force_farmaci_storage:
            candidate_ids.update(_structure_ids_by_prefix(conn, "X - Assistenza farmaceutica"))
        force_protesica = _has_protesica_ausili_signal(text_norm)
        if force_protesica:
            candidate_ids.update(_structure_ids_by_prefix(conn, "IX.5 -"))
        force_personale_reclut = _has_personale_reclutamento_signal(text_norm)
        if force_personale_reclut:
            candidate_ids.update(_structure_ids_by_prefix(conn, "IV.1 -"))
            candidate_ids.update(_structure_ids_by_prefix(conn, "IV.2 -"))
            candidate_ids.update(_structure_ids_by_prefix(conn, "IV.8.1 -"))
        force_cessazione = _has_cessazione_rapporto_signal(text_norm)
        if force_cessazione:
            candidate_ids.update(_structure_ids_by_prefix(conn, "IV.11 -"))
        force_smartworking = _has_smartworking_signal(text_norm)
        if force_smartworking:
            candidate_ids.update(_structure_ids_by_prefix(conn, "IV.5 -"))
        force_contenzioso = _has_contenzioso_signal(text_norm)
        force_sinistro = _has_sinistro_signal(text_norm)
        if force_contenzioso:
            candidate_ids.update(_structure_ids_by_prefix(conn, "III.1 -"))
            candidate_ids.update(_structure_ids_by_prefix(conn, "III.2 -"))

        if not candidate_ids:
            return _empty_result(
                "Nessuna keyword riconosciuta nel testo. Inserire smistamento manualmente.",
                text=text,
            )

        scored: list[StrutturaScore] = []
        for struttura_id in candidate_ids:
            struttura = _load_struttura(conn, struttura_id)
            if not struttura:
                continue
            group_hits = grouped.get(struttura_id, [])
            semantic_norm = sem_norm_by_id.get(struttura_id, 0.0)
            score_obj = _score_struttura(struttura, group_hits, text_norm,
                                         weights, bonus, penalties,
                                         semantic_norm=semantic_norm)
            if force_vi4 and score_obj.denominazione.startswith("VI.4 -"):
                v = 45
                score_obj.breakdown["alienazione_immobile_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_formazione_tirocinio and score_obj.denominazione.startswith("IV.14 -"):
                v = 75
                score_obj.breakdown["tirocinio_formazione_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_sicurezza_dpi and score_obj.denominazione.startswith("VII.3 -"):
                v = 80
                score_obj.breakdown["dpi_sicurezza_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_technical_maintenance and score_obj.denominazione.startswith("VII.2 -"):
                v = 45
                score_obj.breakdown["manutenzione_impianti_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_elevator_maintenance and score_obj.denominazione.startswith("VII.2 -"):
                v = 70
                score_obj.breakdown["ascensore_impianti_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_elevator_maintenance and (
                score_obj.denominazione.startswith("IV.4 -")
                or score_obj.denominazione.startswith("VIII -")
                or score_obj.denominazione.startswith("VIII.")
            ):
                v = -65
                score_obj.breakdown["ascensore_false_friend_penalty"] = v
                score_obj.raw_score += v
                score_obj.score = max(0, score_obj.score + v)
            if force_vehicle_inventory and score_obj.denominazione.startswith("VI.11 -"):
                v = 30
                score_obj.breakdown["automezzo_inventario_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_procurement_tender and score_obj.denominazione.startswith("VI.7 -"):
                v = 85
                score_obj.breakdown["gara_appalti_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_procurement_tender and (
                score_obj.denominazione.startswith("I.20 -")
                or score_obj.denominazione.startswith("II.4 -")
            ):
                v = -70
                score_obj.breakdown["gara_false_friend_penalty"] = v
                score_obj.raw_score += v
                score_obj.score = max(0, score_obj.score + v)
            if force_comunicazione_screening and score_obj.denominazione.startswith("I.20 -"):
                v = 55
                score_obj.breakdown["campagna_screening_comunicazione_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_pagamento_fattura and score_obj.denominazione.startswith("V.2 -"):
                v = 90
                score_obj.breakdown["pagamento_fattura_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_food_safety and score_obj.denominazione.startswith("XII.12 -"):
                v = 80
                score_obj.breakdown["sian_sicurezza_alimentare_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_access_records and score_obj.denominazione.startswith("I.9 -"):
                v = 80
                score_obj.breakdown["accesso_atti_protocollo_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_access_records and score_obj.denominazione == "I - Amministrazione":
                v = -50
                score_obj.breakdown["accesso_atti_padre_penalty"] = v
                score_obj.raw_score += v
                score_obj.score = max(0, score_obj.score + v)
            if force_privacy_email and score_obj.denominazione.startswith("I.7 -"):
                v = 80
                score_obj.breakdown["privacy_destinatari_email_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_farmaci_storage and score_obj.denominazione == "X - Assistenza farmaceutica":
                v = 45
                score_obj.breakdown["farmaci_conservazione_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_protesica and score_obj.denominazione.startswith("IX.5 -"):
                v = 80
                score_obj.breakdown["ausili_protesica_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_personale_reclut and (
                score_obj.denominazione.startswith("IV.1 -")
                or score_obj.denominazione.startswith("IV.2 -")
                or score_obj.denominazione.startswith("IV.8.1 -")
            ):
                v = 60
                score_obj.breakdown["personale_reclutamento_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_personale_reclut and score_obj.denominazione.startswith("VI.12 -"):
                v = -75
                score_obj.breakdown["personale_false_friend_penalty"] = v
                score_obj.raw_score += v
                score_obj.score = max(0, score_obj.score + v)
            if force_cessazione and score_obj.denominazione.startswith("IV.11 -"):
                v = 80
                score_obj.breakdown["cessazione_rapporto_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_smartworking and score_obj.denominazione.startswith("IV.5 -"):
                v = 75
                score_obj.breakdown["smartworking_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_smartworking and score_obj.denominazione.startswith("I.22 -"):
                v = -60
                score_obj.breakdown["smartworking_false_friend_penalty"] = v
                score_obj.raw_score += v
                score_obj.score = max(0, score_obj.score + v)
            if force_contenzioso and force_sinistro and score_obj.denominazione.startswith("III.2 -"):
                v = 85
                score_obj.breakdown["sinistri_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            if force_contenzioso and (not force_sinistro) and score_obj.denominazione.startswith("III.1 -"):
                v = 80
                score_obj.breakdown["contenzioso_rule"] = v
                score_obj.raw_score += v
                score_obj.score = min(100, score_obj.score + v)
            scored.append(score_obj)
    finally:
        conn.close()

    if not scored:
        return _empty_result(
            "Keyword trovate ma nessuna legata a una struttura dell'Atto Aziendale.",
            text=text,
        )

    has_lexical = any(sid is not None for sid in grouped) or bool(
        force_contenzioso or force_personale_reclut or force_cessazione or force_smartworking
    )
    best_sem = max(sem_norm_by_id.values()) if sem_norm_by_id else 0.0
    if not has_lexical and best_sem < sem_fallback_norm:
        return _empty_result(
            "Nessuna keyword riconosciuta nel testo. Inserire smistamento manualmente.",
            text=text,
        )

    # v0.3.5: regole di co-occorrenza (config/cooccurrence_rules.json).
    # Disambiguano i casi in cui keyword generiche dominano (es. acquisti MEPA
    # di servizi software -> Provveditorato senza Sistemi Informativi).
    forced_co: set[str] = set()
    cooc = load_cooccurrence_rules().get("rules", [])
    if cooc:
        padded = f" {text_norm} "

        def _present(term: str) -> bool:
            t = normalize_text(term)
            return bool(t) and f" {t} " in padded

        by_name = {s.denominazione: s for s in scored}
        for rule in cooc:
            all_t = rule.get("all") or []
            any_t = rule.get("any") or []
            if not all_t and not any_t:
                continue
            if all_t and not all(_present(t) for t in all_t):
                continue
            if any_t and not any(_present(t) for t in any_t):
                continue
            target = by_name.get(rule.get("target", ""))
            if target is None:
                continue  # target senza alcun segnale lessicale/semantico: no-op
            b = int(rule.get("bonus", 0))
            if b:
                target.score = min(100, target.score + b)
                target.breakdown["cooccurrence_bonus"] = (
                    target.breakdown.get("cooccurrence_bonus", 0) + b)
            if rule.get("force_co_routing"):
                forced_co.add(target.denominazione)

    # v0.3.9 (#3): tie-break sul punteggio GREZZO (non saturato) + n. keyword
    # distinte, cosi' un tema dominante (molte keyword) batte un aggancio
    # incidentale quando entrambi saturano a 100.
    scored.sort(key=lambda s: (s.score, s.raw_score, len({h.keyword for h in s.hits})), reverse=True)
    top = scored[0]

    if top.score < min_score:
        confidence_label = "bassa"
    elif top.score >= thresholds.get("high_confidence", 75):
        confidence_label = "alta"
    elif top.score >= thresholds.get("medium_confidence", 50):
        confidence_label = "media"
    else:
        confidence_label = "bassa"

    co_routing = []
    def _macro_area(denom: str) -> str:
        return denom.split(".")[0].split(" ")[0].split("-")[0].strip()
    _top_macro = _macro_area(top.denominazione)
    # v0.3.9 (#2): privilegia co-routing da macro-aree (titoli) DIVERSE dal
    # principale: nei documenti multidisciplinari emergono ambiti complementari
    # (es. Legale/Tecnici) invece di duplicati dello stesso titolo.
    _cands = sorted(scored[1:], key=lambda s: (_macro_area(s.denominazione) == _top_macro, -s.score))
    for s in _cands:
        if len(co_routing) >= max_co:
            break
        if (force_sicurezza_dpi and s.denominazione.startswith("I.5 -")
                and not _contains_any(text_norm, ("sicurezza informatica", "cyber", "data breach"))):
            continue
        if force_formazione_tirocinio and (
            s.denominazione.startswith("II.4 -")
            or s.denominazione.startswith("I.10 -")
        ):
            continue
        if force_pagamento_fattura and s.denominazione.startswith("II.4 -"):
            continue
        # v0.3.2: il co-routing automatico richiede corroborazione LESSICALE
        # (almeno un hit keyword/alias condiviso), non la sola vicinanza
        # semantica: evita di proporre uffici solo "tematicamente vicini".
        forced = s.denominazione in forced_co
        if not forced and _macro_area(s.denominazione) == _top_macro:
            continue
        if _allow_auto_co_routing(s, min_co) or forced:
            co_routing.append({
                "ufficio": s.denominazione,
                "tipologia": s.tipologia,
                "email": s.email,
                "score": s.score,
                "motivo": (f"Regola di co-occorrenza: competenza complementare "
                           f"({s.score}/100)." if forced and not s.hits else
                           f"Score elevato ({s.score}) e competenze complementari su keyword: "
                           f"{', '.join(sorted({h.keyword for h in s.hits}))[:200]}"
                           if s.hits else
                           f"Score elevato ({s.score}) per similarita' semantica: "
                           f"competenza complementare da valutare."),
                "fonte": s.fonte[:200],
            })

    co_routing.extend(_office_co_routing(
        text_norm,
        {c["ufficio"] for c in co_routing},
        max(0, max_co - len(co_routing)),
    ))

    co_names = {c["ufficio"] for c in co_routing}
    alternative = []
    for s in scored[1:]:
        if s.denominazione in co_names:
            continue
        if len(alternative) >= max_alternatives:
            break
        alternative.append({
            "ufficio": s.denominazione,
            "tipologia": s.tipologia,
            "score": s.score,
            "motivo_esclusione": _motivo_esclusione(top.score, s.score),
        })

    prio = compute_priority(text, ufficio_priorita_base=top.priorita_base)

    keyword_str = ", ".join(sorted({h.keyword for h in top.hits}))
    if keyword_str:
        rilevanza = f"Keyword rilevanti: {keyword_str}."
    elif top.breakdown.get("semantic_similarity"):
        rilevanza = ("Nessuna keyword esatta a dizionario: associazione per "
                     "similarita' semantica al profilo funzionale della struttura "
                     "(BM25). Verificare prima di confermare.")
    else:
        rilevanza = "Associazione debole: verificare manualmente."
    motivazione = (
        f"Il testo contiene riferimenti riconducibili a {top.denominazione}. "
        f"{rilevanza} "
        f"Confidenza {confidence_label} (score {top.score}/100)."
    )
    if top.motivazione_atto:
        motivazione += f" Riferimento: {top.motivazione_atto[:300]}"

    fonti = []
    if top.fonte:
        fonti.append(top.fonte.strip())
    fonti_extra = sorted({f"Cap. {h.fonte_cap}, p. {h.fonte_pag}"
                          for h in top.hits if h.fonte_cap or h.fonte_pag})
    fonti.extend(fonti_extra)

    keyword_rilevanti = [h.to_dict() for h in top.hits]
    unita_operative = suggest_organizational_units(text)

    return {
        "ufficio_suggerito": top.denominazione,
        "tipologia": top.tipologia,
        "email": top.email,
        "score": top.score,
        "confidence_label": confidence_label,
        "priorita": prio.priorita,
        "criticita": prio.criticita,
        "priorita_dettaglio": prio.to_dict(),
        "motivazione": motivazione,
        "fonti": fonti,
        "keyword_rilevanti": keyword_rilevanti,
        "unita_operative": unita_operative,
        "alternative": alternative,
        "co_routing": co_routing,
        "score_breakdown": top.breakdown,
    }


def _motivo_esclusione(top_score: int, alt_score: int) -> str:
    gap = top_score - alt_score
    if gap <= 5:
        return f"Score molto vicino al principale (gap {gap}): valutare co-routing manuale."
    if gap <= 15:
        return f"Competenza correlata ma secondaria (gap {gap})."
    return f"Competenza marginale rispetto al principale (gap {gap})."


def _empty_result(motivazione: str, *, text: str | None = None) -> dict[str, Any]:
    """Risultato vuoto. Se 'text' e' fornito calcola comunque la priorita'."""
    fallback = {"priorita": "Bassa", "criticita": "Bassa",
                "badge": "\U0001F7E2", "parole_trovate": [],
                "motivazione": "Nessuna analisi disponibile.",
                "suggerimento_operativo": "Inserire smistamento manualmente."}
    if text and text.strip():
        try:
            prio = compute_priority(text, ufficio_priorita_base=None)
            prio_d = prio.to_dict()
            priorita = prio.priorita
            criticita = prio.criticita
        except Exception:
            prio_d = fallback
            priorita = "Bassa"
            criticita = "Bassa"
    else:
        prio_d = fallback
        priorita = "Bassa"
        criticita = "Bassa"
    return {
        "ufficio_suggerito": None,
        "tipologia": "",
        "email": "",
        "score": 0,
        "confidence_label": "nessuna",
        "priorita": priorita,
        "criticita": criticita,
        "priorita_dettaglio": prio_d,
        "motivazione": motivazione,
        "fonti": [],
        "keyword_rilevanti": [],
        "unita_operative": suggest_organizational_units(text) if text else [],
        "alternative": [],
        "co_routing": [],
        "score_breakdown": {},
    }
