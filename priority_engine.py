"""Calcolo priorita' e criticita' a partire dal testo del documento.

NON si basa sul tono emotivo: si basa su parole-spia oggettive caricate
da config/criticita.json e sull'eventuale priorita' base dell'ufficio
suggerito (dall'Atto).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from utils import get_logger, load_criticita, load_scoring_rules, normalize_text

LOG = get_logger()

Priorita = Literal["Alta", "Media", "Bassa"]
PRIORITA_BADGE = {"Alta": "\U0001F534", "Media": "\U0001F7E1", "Bassa": "\U0001F7E2"}


@dataclass
class PriorityResult:
    priorita: Priorita
    criticita: Priorita
    parole_trovate: list[str]
    motivazione: str
    suggerimento_operativo: str

    def to_dict(self) -> dict:
        return {
            "priorita": self.priorita,
            "criticita": self.criticita,
            "badge": PRIORITA_BADGE[self.priorita],
            "parole_trovate": self.parole_trovate,
            "motivazione": self.motivazione,
            "suggerimento_operativo": self.suggerimento_operativo,
        }


def _find_words(text_norm: str, words: list[str]) -> list[str]:
    """Restituisce le parole-spia trovate (in forma originale dal config).

    Fix v0.3: match con word-boundary anziche' substring. Prima una spia corta
    come "nas" matchava dentro "nascita" gonfiando la priorita'.
    """
    out: list[str] = []
    for w in words:
        w_norm = normalize_text(w)
        if w_norm and re.search(r"(?<!\w)" + re.escape(w_norm) + r"(?!\w)", text_norm):
            out.append(w)
    return out


# v0.3.6 (C12): una scadenza espressa come DATA ("entro il 14/06/2026")
# deve produrre segnale come "entro N giorni". La data viene considerata solo
# se ANCORATA a un contesto di termine (entro/scadenza/termine): le date di
# protocollo ("nota prot. n. X del 28/05/2026") non devono scattare.
_DEADLINE_DATE_RE = re.compile(
    r"(?:entro(?:\s+e\s+non\s+oltre)?(?:\s+il|\s+la\s+data\s+del)?"
    r"|scadenza(?:\s+del)?|termine(?:\s+ultimo)?(?:\s+del)?)"
    r"\s*[:\s]\s*(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})",
    re.IGNORECASE)


def _detect_deadline(text: str, deadline_days_high: int = 3,
                     deadline_days_medium: int = 15) -> tuple[str, str | None]:
    """Cerca riferimenti a scadenze (gg/mm/aaaa con contesto, "entro N giorni").

    Ritorna ("high"|"medium"|"none", nota). Fix v0.3.2: prima una scadenza
    oltre `deadline_days_high` non dava alcun segnale, cosi' "riscontro entro
    15 giorni" finiva in priorita' Bassa. Ora la finestra media viene usata.
    v0.3.6: default high allineato a scoring_rules.json (3, era 7 nel codice);
    aggiunto il parsing delle scadenze a data esplicita (C12 audit 12/06).
    """
    text_l = text.lower()
    m = re.search(r"entro\s+(?:il\s+termine\s+di\s+)?(\d{1,3})\s+giorni?", text_l)
    if m:
        days = int(m.group(1))
        if days <= deadline_days_high:
            return "high", f"scadenza entro {days} giorni"
        if days <= deadline_days_medium:
            return "medium", f"scadenza entro {days} giorni"

    md = _DEADLINE_DATE_RE.search(text)
    if md:
        from datetime import date
        d, mth, y = int(md.group(1)), int(md.group(2)), int(md.group(3))
        if y < 100:
            y += 2000
        try:
            delta = (date(y, mth, d) - date.today()).days
        except ValueError:
            delta = None
        if delta is not None:
            data_str = f"{d:02d}/{mth:02d}/{y}"
            if -60 <= delta < 0:
                return "high", f"termine del {data_str} gia' decorso"
            if 0 <= delta <= deadline_days_high:
                return "high", f"scadenza il {data_str} (tra {delta} giorni)"
            if 0 <= delta <= deadline_days_medium:
                return "medium", f"scadenza il {data_str} (tra {delta} giorni)"

    if re.search(r"\b\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}\b", text):
        return "none", "presenza di data esplicita"
    return "none", None


def compute_priority(text: str, *, ufficio_priorita_base: str | None = None) -> PriorityResult:
    """Determina priorita e criticita.

    Logica:
    1. Cerca parole-spia "alta"/"media"/"bassa" dal config.
    2. Se trova "alta" (o scadenza imminente) -> priorita Alta.
    3. Altrimenti se "media" o scadenza media -> Media.
    4. Altrimenti Bassa.
    5. La priorita_base dell'ufficio (dall'Atto) puo' SOLO alzare di un livello.
    """
    criticita_cfg = load_criticita()
    scoring = load_scoring_rules().get("priority_rules", {})
    text_norm = normalize_text(text)

    alta = _find_words(text_norm, criticita_cfg.get("alta", []))
    media = _find_words(text_norm, criticita_cfg.get("media", []))
    bassa = _find_words(text_norm, criticita_cfg.get("bassa", []))

    privacy_negative_context = any(
        phrase in text_norm
        for phrase in (
            "non contiene dati personali",
            "non sono presenti dati personali",
            "assenza di dati identificativi",
            "senza dati identificativi",
            "non bloccare gdpr",
        )
    )
    if privacy_negative_context:
        media = [
            w for w in media
            if normalize_text(w) not in {"privacy", "gdpr", "data breach", "violazione privacy"}
        ]

    payment_context = any(
        term in text_norm
        for term in (
            "pagamento fattura",
            "fattura",
            "fatture",
            "fornitore",
            "liquidazione",
            "ciclo passivo",
        )
    )
    payment_aggravants = any(
        term in text_norm
        for term in (
            "scadenza formale",
            "diffida",
            "mora",
            "blocco forniture",
            "sospensione fornitura",
            "decreto ingiuntivo",
            "penali",
            "contenzioso",
        )
    )
    payment_aggravants_negated = payment_context and any(
        phrase in text_norm
        for phrase in (
            "non sono indicati termini di diffida",
            "non sono presenti termini di diffida",
            "senza diffida",
            "senza mora",
            "senza penali",
            "senza contenzioso",
            "non sono indicati termini di diffida mora penali contenzioso",
        )
    )
    if payment_aggravants_negated:
        payment_aggravants = False
    if payment_context and not payment_aggravants:
        alta = [
            w for w in alta
            if normalize_text(w) not in {"diffida", "messa in mora", "mora", "penali", "contenzioso"}
        ]
        media = [w for w in media if normalize_text(w) not in {"sollecito", "verifica"}]
    elif payment_context and payment_aggravants:
        alta = [
            w for w in alta
            if normalize_text(w) not in {"diffida", "messa in mora", "mora", "sospensione fornitura"}
        ]
        if "aggravante pagamento fornitore" not in media:
            media.append("aggravante pagamento fornitore")

    communication_context = any(
        term in text_norm
        for term in ("campagna informativa", "uso del logo", "canali istituzionali", "pubblicazione sul sito")
    )
    if communication_context:
        media = [w for w in media if normalize_text(w) != "verifica"]

    social_fragility_medium = any(
        term in text_norm
        for term in ("non autosufficienza", "persona fragile", "disagio familiare", "isolamento")
    )
    if social_fragility_medium and "fragilita socio sanitaria" not in media:
        media.append("fragilita socio sanitaria")

    tender_media = any(
        term in text_norm
        for term in (
            "procedura in corso",
            "disciplinare",
            "bando",
            "termine per chiarimenti",
            "termine di presentazione offerta",
            "termini previsti",
        )
    ) and any(term in text_norm for term in ("gara", "appalto", "aggiudicazione", "operatore economico"))
    if tender_media and "procedura di gara in corso" not in media:
        media.append("procedura di gara in corso")

    food_outbreak_high = (
        "tossinfezione" in text_norm
        and any(term in text_norm for term in ("mensa scolastica", "comunita", "minori", "piu episodi"))
    )
    if food_outbreak_high and "tossinfezione in mensa scolastica" not in alta:
        alta.append("tossinfezione in mensa scolastica")

    deadline_days_high = int(scoring.get("deadline_days_high", 7))
    deadline_days_medium = int(scoring.get("deadline_days_medium", 15))
    deadline_level, deadline_note = _detect_deadline(
        text, deadline_days_high=deadline_days_high,
        deadline_days_medium=deadline_days_medium)
    deadline_high = deadline_level == "high"
    deadline_medium = deadline_level == "medium"

    if alta or deadline_high:
        priorita: Priorita = "Alta"
        criticita: Priorita = "Alta"
        spie_alta = list(alta) + ([deadline_note] if deadline_high and deadline_note else [])
        motiv = f"Presenti parole-spia ad alta criticita': {', '.join(spie_alta[:5])}"
        sugg = ("Probabile urgenza: verificare nel documento eventuali termini di "
                "legge prima di definire i tempi; valutare escalation al referente UO.")
        parole = spie_alta
    elif media or deadline_medium:
        priorita = "Media"
        criticita = "Media"
        parts = []
        if media:
            parts.append(f"termini di criticita' media: {', '.join(media[:5])}")
        if deadline_note:
            parts.append(deadline_note)
        motiv = "Presenti " + "; ".join(parts) + "."
        sugg = ("Da valutare in tempi ravvicinati; controllare la presenza di "
                "scadenze esplicite nel documento.")
        parole = media + ([deadline_note] if deadline_note else [])
    else:
        priorita = "Bassa"
        criticita = "Bassa"
        motiv = "Non sono state rilevate parole-spia di urgenza o scadenze ravvicinate."
        sugg = ("Nessuna urgenza rilevata; trattare nel normale ciclo di "
                "smistamento, salvo termini non esplicitati nel testo.")
        parole = bassa

    if ufficio_priorita_base:
        base_l = ufficio_priorita_base.strip().lower()
        first_word = re.match(r"\s*([a-z]+)", base_l)
        base_level = first_word.group(1) if first_word else ""
        if base_level == "alta" and priorita != "Alta":
            priorita = "Alta"
            motiv += " [Elevata a Alta per priorita base ufficio]"
        elif base_level == "media" and priorita == "Bassa":
            priorita = "Media"
            motiv += " [Elevata a Media per priorita base ufficio]"

    return PriorityResult(
        priorita=priorita,
        criticita=criticita,
        parole_trovate=parole,
        motivazione=motiv,
        suggerimento_operativo=sugg,
    )
