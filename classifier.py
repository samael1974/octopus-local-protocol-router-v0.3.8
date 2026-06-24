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
            scored.append(_score_struttura(struttura, group_hits, text_norm,
                                           weights, bonus, penalties,
                                           semantic_norm=semantic_norm))
    finally:
        conn.close()

    if not scored:
        return _empty_result(
            "Keyword trovate ma nessuna legata a una struttura dell'Atto Aziendale.",
            text=text,
        )

    has_lexical = any(sid is not None for sid in grouped)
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

    scored.sort(key=lambda s: s.score, reverse=True)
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
    for s in scored[1:]:
        if len(co_routing) >= max_co:
            break
        # v0.3.2: il co-routing automatico richiede corroborazione LESSICALE
        # (almeno un hit keyword/alias condiviso), non la sola vicinanza
        # semantica: evita di proporre uffici solo "tematicamente vicini".
        forced = s.denominazione in forced_co
        if (s.score >= min_co and s.hits) or forced:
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
        motivazione += f" Riferimento Atto: {top.motivazione_atto[:300]}"

    fonti = []
    if top.fonte:
        fonti.append(top.fonte.strip())
    fonti_extra = sorted({f"Cap. {h.fonte_cap}, p. {h.fonte_pag}"
                          for h in top.hits if h.fonte_cap or h.fonte_pag})
    fonti.extend(fonti_extra)

    keyword_rilevanti = [h.to_dict() for h in top.hits]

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
        "alternative": [],
        "co_routing": [],
        "score_breakdown": {},
    }
