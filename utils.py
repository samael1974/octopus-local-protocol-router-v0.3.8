"""Utility helpers condivise: paths, config, logging, normalizzazione testo IT.

Tutti i moduli importano da qui le funzioni di base. Niente dipendenze esterne.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import unicodedata
from dataclasses import dataclass
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

# Root del progetto = cartella che contiene questo file
PROJECT_ROOT: Path = Path(__file__).resolve().parent

_LOGGER_NAME = "octopus"
_logger_configured = False


def project_path(*parts: str) -> Path:
    """Risolve un percorso relativo alla root del progetto."""
    return PROJECT_ROOT.joinpath(*parts)


def load_json(path: str | Path) -> dict[str, Any]:
    """Carica un JSON da disco, restituisce dict vuoto se il file non esiste."""
    p = Path(path)
    if not p.is_absolute():
        p = project_path(str(p))
    if not p.exists():
        return {}
    with p.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str | Path, data: dict[str, Any]) -> None:
    p = Path(path)
    if not p.is_absolute():
        p = project_path(str(p))
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_app_settings() -> dict[str, Any]:
    """Singola sorgente di verita' per la configurazione applicativa.

    Se esiste `config/app_settings.local.json` ne unisce i valori sopra ai
    default (deep merge sui dizionari di primo livello). Questo permette a
    ciascun utente di puntare ai propri file knowledge senza modificare
    `app_settings.json` che e' versionato e contiene i path demo.
    """
    base = load_json("config/app_settings.json")
    local = load_json("config/app_settings.local.json")
    if not local:
        return base
    out = dict(base)
    for k, v in local.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            merged = dict(out[k])
            merged.update(v)
            out[k] = merged
        else:
            out[k] = v
    return out


def load_criticita() -> dict[str, list[str]]:
    raw = load_json("config/criticita.json")
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def load_scoring_rules() -> dict[str, Any]:
    return load_json("config/scoring_rules.json")


def load_cooccurrence_rules() -> dict[str, Any]:
    """Regole di co-occorrenza (v0.3.5): file opzionale, {} se assente."""
    return load_json("config/cooccurrence_rules.json")


def get_logger() -> logging.Logger:
    """Logger applicativo: console + file rotante locale. Mai inviato in rete."""
    global _logger_configured
    logger = logging.getLogger(_LOGGER_NAME)
    if _logger_configured:
        return logger

    settings = load_app_settings()
    log_path = project_path(settings.get("paths", {}).get("log_file", "logs/octopus.log"))
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    fh = RotatingFileHandler(log_path, maxBytes=512_000, backupCount=3, encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    ch = logging.StreamHandler()
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    _logger_configured = True
    return logger


# ---------------------------------------------------------------------------
# Normalizzazione testo italiano
# ---------------------------------------------------------------------------

_PUNCT_RE = re.compile(r"[^\w\s]", flags=re.UNICODE)
_MULTISPACE_RE = re.compile(r"\s+")
# Trattini tipografici (en-dash, em-dash, minus) -> spazio, come l'ASCII '-'.
# Fix v0.3: prima '–' (U+2013) veniva sostituito con spazio ma '-' ASCII era
# preservato: "Distretti 1–4" e "Distretti 1-4" normalizzavano in modo diverso
# e 21 alias restavano orfani (non collegati ad alcuna struttura dell'Atto).
# Ora TUTTI i trattini e '/' diventano spazio: "medico-legale" matcha anche
# "medico legale".
_DASH_TRANSLATE = str.maketrans({"–": " ", "—": " ", "−": " ", "-": " ", "/": " "})


def strip_accents(text: str) -> str:
    """Rimuove diacritici mantenendo le lettere (NFKD)."""
    nf = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nf if not unicodedata.combining(c))



# Titoli standard dei programmi di finanziamento (boilerplate PNRR): presenti
# nell'oggetto di ogni atto dell'investimento a prescindere dalla competenza.
# Vengono rimossi dopo la normalizzazione per non instradare il routing
# (restano i riferimenti specifici, es. "casa della comunita di nogara").
_PNRR_TITLES = (
    "case della comunita e presa in carico della persona",
    "rafforzamento dell assistenza sanitaria intermedia e delle sue strutture ospedali di comunita",
    "rafforzamento dell assistenza sanitaria intermedia e delle sue strutture ospedali della comunita",
    "digitalizzazione innovazione e sicurezza della pubblica amministrazione",
)

_ADMIN_CODE_RE = re.compile(r"\b(?:CIG|CUP)\b[\s.:]*[A-Z0-9]{6,16}\b", re.IGNORECASE)


def normalize_text(text: str, *, keep_accents: bool = False) -> str:
    """Normalizza testo per matching: lowercase, niente punteggiatura, spazi singoli.

    keep_accents=False (default) è la forma usata per i confronti.
    """
    if not text:
        return ""
    # Scrub codici amministrativi (CIG/CUP di progetto): evitano falsi positivi
    # con l'alias "CUP" (Centro Unico Prenotazioni) e rumore nel matching.
    text = _ADMIN_CODE_RE.sub(" ", text)
    out = text.lower()
    if not keep_accents:
        out = strip_accents(out)
    out = out.translate(_DASH_TRANSLATE)
    out = _PUNCT_RE.sub(" ", out)
    out = _MULTISPACE_RE.sub(" ", out).strip()
    for _title in _PNRR_TITLES:
        if _title in out:
            out = out.replace(_title, " ")
    out = _MULTISPACE_RE.sub(" ", out).strip()
    return out


def tokenize(text: str) -> list[str]:
    """Tokenizer molto semplice: split su whitespace dopo normalize."""
    return normalize_text(text).split()


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# PII — rilevazione + anonimizzazione (pipeline GDPR-first, spec OCTOPUS v3.4)
# ---------------------------------------------------------------------------

_CF_RE = re.compile(r"\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?39[\s\-]?)?(?:3\d{2}[\s\-]?\d{6,7}|0\d{1,3}[\s\-]?\d{6,8})(?!\d)")
_EMAIL_RE = re.compile(r"\b[\w\.\-]+@[\w\.\-]+\.\w{2,}\b")
_PII_PLACEHOLDER_RE = re.compile(
    r"\[(?:NOME_E_COGNOME|CODICE_FISCALE|TELEFONO_PRIVATO|EMAIL_PERSONALE)_NON_OSCURAT[OA]\]",
    re.IGNORECASE,
)

# Rilevazione nomi di persona: euristica trigger-based (bassi falsi positivi).
# Cattura "Nome Cognome" SOLO dopo titoli/contesti che indicano una persona
# fisica: Sig./Sig.ra/Dott./Dr./paziente/assistito/utente/firmato/in fede ecc.
# Volutamente NON usa il pattern generico "due parole maiuscole" che in testi
# istituzionali esplode di falsi positivi (Direzione Generale, Affari Generali).
_NAME_TRIGGER_RE = re.compile(
    r"(?i:\b(?:sig\.?(?:ra|na)?|sigg\.?|dott\.?(?:ssa)?|dr\.?(?:ssa)?|prof\.?(?:ssa)?|"
    r"avv\.?|ing\.?|geom\.?|rag\.?|paziente|assistit[oa]|utente|interessat[oa]|"
    r"firmato|in fede|cordiali saluti|distinti saluti))[,:\s]+"
    r"((?:[A-ZÀ-Þ][a-zà-þ']+)(?:\s+[A-ZÀ-Þ][a-zà-þ']+){1,2})",
    re.UNICODE,
)


@dataclass
class PIIScan:
    codici_fiscali: int
    telefoni: int
    email_non_istituzionali: int
    nomi_persona: int
    has_pii: bool
    dettagli: list[str]
    dati_sanitari: int = 0
    placeholder_pii: int = 0

    @property
    def has_identifying_pii(self) -> bool:
        """True solo per dati personali identificativi o placeholder non oscurati."""
        return bool(
            self.codici_fiscali
            or self.telefoni
            or self.email_non_istituzionali
            or self.nomi_persona
            or self.placeholder_pii
        )

    def elenco_da_oscurare(self) -> list[str]:
        """Elenco sintetico (per l'operatore) degli elementi da oscurare.
        NON ripete i valori PII: solo tipologia e conteggio (data minimization)."""
        out = []
        if self.codici_fiscali:
            out.append(f"{self.codici_fiscali} codice/i fiscale/i")
        if self.placeholder_pii:
            out.append(f"{self.placeholder_pii} placeholder PII non oscurato/i")
        if self.nomi_persona:
            out.append(f"{self.nomi_persona} nome/i di persona (preceduti da titolo o firma)")
        if self.telefoni:
            out.append(f"{self.telefoni} numero/i di telefono")
        if self.email_non_istituzionali:
            out.append(f"{self.email_non_istituzionali} email personale/i non istituzionale/i")
        if self.dati_sanitari:
            out.append(f"{self.dati_sanitari} riferimento/i sanitari generici da verificare")
        return out


_ISTITUZIONALE_HINT = ("aulss", "veneto.it", "regione.veneto", "pec.", "@asst", "@ulss")

# Dati particolari ex art. 9 GDPR (sanitari): rilevazione lessicale prudente.
# Servono a rafforzare l'avviso, non a sostituire il giudizio dell'operatore.
_HEALTH_TERMS = (
    "ricovero", "cartella clinica", "diagnosi", "referto", "anamnesi",
    "dimissione ospedaliera", "day hospital", "radioterapia", "chemioterapia",
    "patologia", "prestazione sanitaria", "esito esame", "terapia oncologica",
    "percorso oncologico", "reparto di degenza",
)
import re as _re_health
_HEALTH_RE = _re_health.compile(
    r"(?<!\w)(?:" + "|".join(_re_health.escape(t) for t in _HEALTH_TERMS) + r")(?!\w)",
    _re_health.IGNORECASE,
)


def scan_pii(text: str) -> PIIScan:
    """Rilevazione PII: CF, telefoni, email personali, nomi di persona.

    Pipeline GDPR-first (spec OCTOPUS v3.4): se config privacy.block_on_pii è
    true, l'app blocca l'elaborazione finché l'operatore non sceglie tra
    anonimizzazione automatica o autorizzazione esplicita.
    """
    t = text or ""
    cf = len(_CF_RE.findall(t))
    tel = len(_PHONE_RE.findall(t))
    emails = _EMAIL_RE.findall(t)
    non_ist = sum(1 for e in emails if not any(h in e.lower() for h in _ISTITUZIONALE_HINT))
    nomi = len(set(m.group(1) for m in _NAME_TRIGGER_RE.finditer(t)))
    placeholders = len(_PII_PLACEHOLDER_RE.findall(t))
    salute = len(_HEALTH_RE.findall(t))
    dettagli: list[str] = []
    if cf:
        dettagli.append("codice fiscale")
    if placeholders:
        dettagli.append("placeholder PII non oscurato")
    if nomi:
        dettagli.append("nome e cognome di persona fisica")
    if tel:
        dettagli.append("numero di telefono")
    if non_ist:
        dettagli.append("email personale")
    if salute:
        dettagli.append("dati sanitari (art. 9 GDPR)")
    return PIIScan(
        codici_fiscali=cf,
        telefoni=tel,
        email_non_istituzionali=non_ist,
        nomi_persona=nomi,
        dati_sanitari=salute,
        placeholder_pii=placeholders,
        has_pii=(cf > 0 or tel > 0 or non_ist > 0 or nomi > 0 or placeholders > 0),
        dettagli=dettagli,
    )


def anonymize_text(text: str) -> str:
    """Maschera le PII rilevate sostituendole con placeholder neutri.

    Usata dal percorso 'Elabora versione anonimizzata': la classificazione
    avviene sul testo mascherato, il testo originale NON viene salvato.
    """
    t = text or ""
    t = _CF_RE.sub("[CF_OSCURATO]", t)
    t = _PII_PLACEHOLDER_RE.sub("[PII_OSCURATA]", t)
    t = _NAME_TRIGGER_RE.sub(lambda m: m.group(0).replace(m.group(1), "[NOME_OSCURATO]"), t)
    t = _PHONE_RE.sub("[TEL_OSCURATO]", t)

    def _mask_email(m: re.Match) -> str:
        e = m.group(0)
        return e if any(h in e.lower() for h in _ISTITUZIONALE_HINT) else "[EMAIL_OSCURATA]"

    t = _EMAIL_RE.sub(_mask_email, t)
    return t
