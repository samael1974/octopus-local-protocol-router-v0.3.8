"""DocSuite dry-run preview for Octopus results.

This module deliberately does not call DocSuite endpoints. It only builds a
stable suggestion object and local JSON/CSV exports that an operator can review
before using DocSuite as the official protocol system.
"""

from __future__ import annotations

import csv
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from utils import normalize_text, project_path, scan_pii, sha256_text

EXPORT_VERSION = "octopus-docsuite-preview-v1"
DOCSUITE_EXPORT_DIR = project_path("data/docsuite_exports")
DOCSUITE_CONFIG_EXAMPLE = project_path("config/docsuite_integration.example.yaml")


@dataclass
class ClassificationSuggestion:
    expected_system: str = "titolario_581_2026"
    suggested_code: str = ""
    suggested_title: str = ""
    level: str = "da_verificare"
    confidence: int = 0
    status: str = "DA_VERIFICARE"
    reason: str = ""


@dataclass
class SecondaryOfficeSuggestion:
    office: str
    score: int
    routing_type: str = "conoscenza"
    reason: str = ""


@dataclass
class FunctionalRoutingSuggestion:
    primary_office: str = ""
    primary_score: int = 0
    secondary_offices: list[SecondaryOfficeSuggestion] = field(default_factory=list)
    routing_status: str = "da_verificare"


@dataclass
class PrioritySuggestion:
    level: str = "Bassa"
    reason: str = ""
    trigger_terms: list[str] = field(default_factory=list)


@dataclass
class FascicleHint:
    suggested: bool = False
    classification_code: str = ""
    fascicle_type_hint: str = "da_verificare"
    reason: str = "Piano di fascicolazione locale non configurato."


@dataclass
class ConservationHint:
    managed_by: str = "DocSuite/BiblosDS/Conservatore"
    octopus_action: str = "nessuna conservazione; solo suggerimento"


@dataclass
class DocSuitePreview:
    protocol_type_hint: str = "ingresso"
    container_hint: str | None = None
    sender_hint: str = "mittente generico o da verificare"
    recipient_sector_hint: str = ""
    distribution_type_hint: str = "da_verificare"
    fascicle_hint: FascicleHint = field(default_factory=FascicleHint)
    conservation_hint: ConservationHint = field(default_factory=ConservationHint)


@dataclass
class GdprSuggestion:
    blocked: bool = False
    redaction_applied: bool = False
    pii_types_detected: list[str] = field(default_factory=list)


@dataclass
class OperatorActionSuggestion:
    recommended_action: str = "conferma"
    human_review_required: bool = True
    notes: str = ""


@dataclass
class OctopusProtocolSuggestion:
    source_id: str
    input_type: str
    original_subject: str
    suggested_docsuite_subject: str
    subject_redacted: bool
    classification: ClassificationSuggestion
    functional_routing: FunctionalRoutingSuggestion
    priority: PrioritySuggestion
    docsuite_preview: DocSuitePreview
    gdpr: GdprSuggestion
    operator_action: OperatorActionSuggestion
    export_version: str = EXPORT_VERSION

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _classification_code(title: str) -> str:
    match = re.match(r"^\s*([IVXLCDM]+(?:\.\d+)*)\b", title or "")
    return match.group(1) if match else ""


def _classification_level(code: str, title: str) -> str:
    if not code:
        return "da_verificare"
    if "." not in code:
        return "titolo"
    if code.count(".") == 1:
        return "classe"
    if code.count(".") == 2:
        return "sottoclasse"
    return "voce"


def _clean_subject(value: str, max_len: int = 180) -> tuple[str, bool]:
    original = value or "Documento da classificare"
    cleaned = re.sub(r"\[[A-Z_]+_NON_OSCURAT[OA]\]", "[PII_OSCURATA]", original)
    cleaned = re.sub(r"\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b", "[CF_OSCURATO]", cleaned)
    cleaned = re.sub(r"\b[\w.\-]+@[\w.\-]+\.\w{2,}\b", "[EMAIL_OSCURATA]", cleaned)
    cleaned = " ".join(cleaned.split())
    redacted = cleaned != original
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 1].rstrip() + "."
    return cleaned, redacted


def suggest_docsuite_subject(text: str, result: dict[str, Any], metadata: dict[str, Any] | None = None) -> tuple[str, bool]:
    meta = metadata or {}
    text_l = (text or "").lower()
    original = (meta.get("oggetto") or "").strip()
    patterns = [
        (("ascensore", "ascensori"), "Richiesta ripristino ascensore fuori servizio presso sede sanitaria"),
        (("diffida", "sospensione fornitura"), "Diffida per mancato pagamento fattura e possibile sospensione fornitura"),
        (("procedura di gara", "aggiudicazione", "disciplinare"), "Chiarimenti su procedura di gara e documentazione amministrativa"),
        (("fattura", "liquidazione", "ciclo passivo"), "Sollecito pagamento fattura fornitore senza aggravanti formali"),
        (("mensa scolastica", "tossinfezione", "ristorazione collettiva"), "Segnalazione sospetta tossinfezione in mensa scolastica e attivazione SIAN"),
        (("certificazione medico-legale", "medico legale"), "Richiesta duplicato certificazione medico-legale"),
        (("accesso civico", "foia"), "Istanza di accesso documentale civico FOIA e gestione documentale"),
        (("sollecito", "accesso agli atti"), "Sollecito istanza di accesso agli atti protocollata"),
        (("accesso documentale", "accesso agli atti", "istanza di accesso", "foia"), "Istanza di accesso documentale protocollata in attesa di riscontro"),
        (("veicolo aziendale", "parco automezzi", "rottamazione"), "Dismissione automezzo aziendale e rottamazione veicolo"),
        (("automezzo", "parco mezzi"), "Dismissione automezzo aziendale e aggiornamento parco mezzi"),
        (("corso obbligatorio", "formazione", "attestati"), "Aggiornamento attestati corso obbligatorio per personale"),
        (("ausili", "non autosufficienza"), "Richiesta informazioni su ausili e non autosufficienza"),
        (("disagio familiare", "persona fragile"), "Richiesta supporto per disagio familiare da verificare"),
        (("rifiuti sanitari", "smaltimento"), "Segnalazione rifiuti sanitari in area non idonea"),
        (("postazione informatica", "applicativo", "stampante"), "Malfunzionamento postazione informatica accettazione ambulatoriale"),
        (("near miss", "rischio clinico"), "Segnalazione near miss clinico e analisi rischio"),
        (("dpi", "rischio biologico"), "Carenza DPI per attivita con rischio biologico"),
        (("cane vagante", "randagismo"), "Segnalazione cane vagante presso accesso struttura sanitaria"),
        (("campagna informativa", "logo aziendale"), "Richiesta comunicazione campagna informativa istituzionale"),
        (("mobilita interna", "mobilita esterna"), "Richiesta chiarimenti su mobilita interna del personale"),
        (("fascicolo", "fascicolazione"), "Richiesta gestione procedimento e fascicolo documentale"),
    ]
    subject = original[:180] if original else "Documento da classificare"
    for needles, candidate in patterns:
        if any(needle in text_l for needle in needles):
            subject = candidate
            break
    if result.get("priorita") == "Alta" and "priorita" not in subject.lower():
        subject += " - priorita alta"
    return _clean_subject(subject)


def _classification_status(score: int, code: str, gdpr_blocked: bool) -> str:
    if gdpr_blocked:
        return "NON_ASSEGNARE"
    if not code:
        return "DA_VERIFICARE"
    if "." not in code:
        return "DA_VERIFICARE"
    if score >= 75 and "." in code:
        return "PASS"
    if score >= 50:
        return "DA_VERIFICARE"
    return "DA_VERIFICARE"


def _routing_type_for_secondary(unit: dict[str, Any], text_norm: str) -> str:
    name = normalize_text(unit.get("unita", ""))
    if any(term in text_norm for term in ("per conoscenza", "conoscenza", "cc ", "copia conoscenza")):
        return "conoscenza"
    if "prevenzione e protezione" in name and not any(
        term in text_norm for term in ("pericolo", "caduta", "persone bloccate", "evacuazione", "incidente")
    ):
        return "co-routing-condizionale"
    return "conoscenza"


def _routing_status(result: dict[str, Any], code: str) -> str:
    units = result.get("unita_operative", []) or []
    if not units:
        return "non_assegnare"
    if not code or result.get("score", 0) < 75:
        return "da_verificare"
    title_macro = code.split(".", 1)[0]
    primary = normalize_text(units[0].get("unita", ""))
    technical_divergence = title_macro in {"VII", "XII"} and primary
    administrative_divergence = title_macro in {"I", "V", "VI"} and primary
    if technical_divergence or administrative_divergence:
        return "coerente"
    return "da_verificare"


def _protocol_type_hint(metadata: dict[str, Any], text: str) -> str:
    file_type = (metadata.get("file_type") or "").lower()
    text_l = (text or "").lower()
    if "pec" in file_type or "pec" in text_l or "mittente:" in text_l:
        return "ingresso"
    if "per conoscenza" in text_l and "tra uffici" in text_l:
        return "tra_uffici"
    return "ingresso"


def _fascicle_hint(text: str, code: str) -> FascicleHint:
    text_norm = normalize_text(text)
    wants_fascicle = any(term in text_norm for term in ("fascicolo", "fascicolazione", "pratica"))
    wants_fascicle = wants_fascicle or (
        "procedimento" in text_norm and "senza indicazione di procedimento" not in text_norm
    )
    if wants_fascicle:
        return FascicleHint(
            suggested=True,
            classification_code=code,
            fascicle_type_hint="procedimento" if "procedimento" in text_norm else "da_verificare",
            reason="Solo hint: verificare piano di fascicolazione in DocSuite prima di operare.",
        )
    return FascicleHint(
        suggested=False,
        classification_code=code,
        fascicle_type_hint="da_verificare",
        reason="Piano di fascicolazione locale non configurato.",
    )


def _gdpr_info(text: str, pii_info: dict[str, Any] | None = None) -> GdprSuggestion:
    pii = scan_pii(text or "")
    pii_types = pii.elenco_da_oscurare()
    redaction = bool((pii_info or {}).get("anonimizzato"))
    blocking_identifiers = bool(
        pii.codici_fiscali
        or pii.telefoni
        or pii.email_non_istituzionali
        or pii.nomi_persona
        or getattr(pii, "placeholder_pii", 0)
    )
    blocked = bool(blocking_identifiers and not redaction)
    return GdprSuggestion(blocked=blocked, redaction_applied=redaction, pii_types_detected=pii_types)


def build_protocol_suggestion(
    *,
    text: str,
    result: dict[str, Any],
    metadata: dict[str, Any] | None = None,
    pii_info: dict[str, Any] | None = None,
    source_id: str | None = None,
) -> OctopusProtocolSuggestion:
    meta = metadata or {}
    input_type = meta.get("file_type") or "text"
    source = source_id or str(meta.get("document_id") or sha256_text((text or "")[:500])[:16])
    gdpr = _gdpr_info(text, pii_info)
    title = result.get("ufficio_suggerito") or ""
    code = _classification_code(title)
    score = int(result.get("score") or 0)
    class_status = _classification_status(score, code, gdpr.blocked)
    subject, redacted = suggest_docsuite_subject(text, result, meta)
    if gdpr.blocked:
        subject, redacted = _clean_subject("Documento non esportabile per verifica privacy")
    units = result.get("unita_operative", []) or []
    primary = units[0] if units else {}
    text_norm = normalize_text(text)
    secondaries = [
        SecondaryOfficeSuggestion(
            office=unit.get("unita", ""),
            score=int(unit.get("score") or 0),
            routing_type=_routing_type_for_secondary(unit, text_norm),
            reason=unit.get("motivo", ""),
        )
        for unit in units[1:3]
    ]
    routing = FunctionalRoutingSuggestion(
        primary_office=primary.get("unita", ""),
        primary_score=int(primary.get("score") or 0),
        secondary_offices=secondaries,
        routing_status=_routing_status(result, code),
    )
    prio_detail = result.get("priorita_dettaglio", {}) or {}
    priority = PrioritySuggestion(
        level=result.get("priorita") or "Bassa",
        reason=prio_detail.get("motivazione", ""),
        trigger_terms=prio_detail.get("parole_trovate", []) or [],
    )
    distribution = "competenza" if routing.primary_office and routing.routing_status == "coerente" else "da_verificare"
    preview = DocSuitePreview(
        protocol_type_hint=_protocol_type_hint(meta, text),
        sender_hint="mittente generico o da verificare",
        recipient_sector_hint=routing.primary_office,
        distribution_type_hint=distribution,
        fascicle_hint=_fascicle_hint(text, code),
    )
    review = gdpr.blocked or class_status != "PASS" or routing.routing_status != "coerente"
    action = "blocca_gdpr" if gdpr.blocked else ("conferma" if not review else "correggi")
    suggestion = OctopusProtocolSuggestion(
        source_id=source,
        input_type=input_type,
        original_subject=meta.get("oggetto") or "",
        suggested_docsuite_subject=subject,
        subject_redacted=redacted or gdpr.redaction_applied,
        classification=ClassificationSuggestion(
            suggested_code=code,
            suggested_title=title,
            level=_classification_level(code, title),
            confidence=score,
            status=class_status,
            reason=result.get("motivazione") or "",
        ),
        functional_routing=routing,
        priority=priority,
        docsuite_preview=preview,
        gdpr=gdpr,
        operator_action=OperatorActionSuggestion(
            recommended_action=action,
            human_review_required=True if gdpr.blocked else review,
            notes="DocSuite resta il sistema ufficiale; Octopus produce solo suggerimenti dry-run.",
        ),
    )
    return suggestion


def build_docsuite_payload_preview(suggestion: OctopusProtocolSuggestion) -> dict[str, Any]:
    return {
        "dry_run": True,
        "protocol": {
            "type": suggestion.docsuite_preview.protocol_type_hint,
            "subject": suggestion.suggested_docsuite_subject,
            "classification": {
                "code": suggestion.classification.suggested_code,
                "title": suggestion.classification.suggested_title,
            },
            "sender": {
                "type": "generic",
                "value": suggestion.docsuite_preview.sender_hint,
            },
            "recipient_sector": suggestion.docsuite_preview.recipient_sector_hint,
            "distribution": {
                "type": suggestion.docsuite_preview.distribution_type_hint,
                "primary_office": suggestion.functional_routing.primary_office,
                "secondary_offices": [
                    {
                        "office": office.office,
                        "score": office.score,
                        "routing_type": office.routing_type,
                    }
                    for office in suggestion.functional_routing.secondary_offices
                ],
            },
            "fascicle": {
                "suggestion_only": True,
                "classification_code": suggestion.docsuite_preview.fascicle_hint.classification_code,
                "type_hint": suggestion.docsuite_preview.fascicle_hint.fascicle_type_hint,
            },
        },
        "octopus": {
            "priority": suggestion.priority.level,
            "confidence": suggestion.classification.confidence,
            "human_review_required": suggestion.operator_action.human_review_required,
            "notes": suggestion.operator_action.notes,
        },
    }


def validate_docsuite_readiness(suggestion: OctopusProtocolSuggestion) -> list[str]:
    warnings: list[str] = []
    if suggestion.classification.status == "DA_VERIFICARE":
        warnings.append("Classificazione da verificare prima dell'inserimento in DocSuite.")
    if suggestion.functional_routing.routing_status == "da_verificare":
        warnings.append("Routing funzionale non completamente determinato.")
    code = suggestion.classification.suggested_code
    if code and "." not in code:
        warnings.append("Voce titolario generica: valutare sottoclasse/voce figlia.")
    if suggestion.functional_routing.routing_status == "da_verificare" and suggestion.functional_routing.primary_office:
        warnings.append("Classificazione archivistica e routing funzionale divergono: verificare manualmente.")
    warnings.append("Tabella titolo->settore non configurata: non automatizzare lo smistamento.")
    if suggestion.gdpr.blocked:
        warnings.append("Non esportare verso DocSuite finche' i dati personali non sono oscurati.")
    if suggestion.docsuite_preview.fascicle_hint.suggested:
        warnings.append("Fascicolazione solo come hint: verificare piano e fascicolo in DocSuite.")
    subject_text = normalize_text(suggestion.original_subject + " " + suggestion.suggested_docsuite_subject)
    if "pec" in subject_text and any(term in subject_text for term in ("xml incompleto", "interoperabilita incompleta", "daticert incompleto")):
        warnings.append("PEC/interoperabilita da verificare; usare contenuto testuale come fallback.")
    return warnings


def _export_row(suggestion: OctopusProtocolSuggestion, warnings: list[str]) -> dict[str, Any]:
    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "source_id": suggestion.source_id,
        "original_subject": suggestion.original_subject,
        "suggested_docsuite_subject": suggestion.suggested_docsuite_subject,
        "suggested_code": suggestion.classification.suggested_code,
        "suggested_title": suggestion.classification.suggested_title,
        "classification_confidence": suggestion.classification.confidence,
        "classification_status": suggestion.classification.status,
        "primary_office": suggestion.functional_routing.primary_office,
        "primary_score": suggestion.functional_routing.primary_score,
        "secondary_offices": "; ".join(o.office for o in suggestion.functional_routing.secondary_offices),
        "distribution_type_hint": suggestion.docsuite_preview.distribution_type_hint,
        "priority": suggestion.priority.level,
        "gdpr_blocked": suggestion.gdpr.blocked,
        "human_review_required": suggestion.operator_action.human_review_required,
        "operator_action": suggestion.operator_action.recommended_action,
        "reason": " | ".join(warnings) or suggestion.classification.reason,
    }


def export_docsuite_preview(suggestion: OctopusProtocolSuggestion) -> dict[str, Path | None]:
    DOCSUITE_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    warnings = validate_docsuite_readiness(suggestion)
    if suggestion.gdpr.blocked:
        return {"json": None, "csv": None, "session_json": None, "session_csv": None}
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_source = re.sub(r"[^A-Za-z0-9_.-]+", "_", suggestion.source_id)[:50]
    payload = {
        "suggestion": suggestion.to_dict(),
        "payload_preview": build_docsuite_payload_preview(suggestion),
        "warnings": warnings,
    }
    json_path = DOCSUITE_EXPORT_DIR / f"docsuite_preview_{safe_source}_{stamp}.json"
    csv_path = DOCSUITE_EXPORT_DIR / f"docsuite_preview_{safe_source}_{stamp}.csv"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    row = _export_row(suggestion, warnings)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)

    session_json = DOCSUITE_EXPORT_DIR / f"docsuite_preview_session_{datetime.now():%Y%m%d}.json"
    session_csv = DOCSUITE_EXPORT_DIR / f"docsuite_preview_session_{datetime.now():%Y%m%d}.csv"
    existing: list[dict[str, Any]] = []
    if session_json.exists():
        try:
            existing = json.loads(session_json.read_text(encoding="utf-8"))
        except Exception:
            existing = []
    existing.append(payload)
    session_json.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    write_header = not session_csv.exists()
    with session_csv.open("a", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(row))
        if write_header:
            writer.writeheader()
        writer.writerow(row)
    return {"json": json_path, "csv": csv_path, "session_json": session_json, "session_csv": session_csv}
