"""DocSuite compatibility stress tests for Octopus dry-run preview."""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from classifier import classify
from docsuite_preview import (build_docsuite_payload_preview,
                              build_protocol_suggestion,
                              export_docsuite_preview,
                              validate_docsuite_readiness)
from utils import project_path, scan_pii

DOCSUITE_STRESS_PATH = project_path("data/stress_tests/octopus_docsuite_compat_tests.json")
DOCSUITE_RESULTS_JSON = project_path("data/stress_tests/octopus_docsuite_compat_results.json")
DOCSUITE_RESULTS_CSV = project_path("data/stress_tests/octopus_docsuite_compat_results.csv")


DEFAULT_DOCSUITE_TESTS: list[dict[str, Any]] = [
    {
        "id": "DST-001-OGGETTO-BREVE",
        "oggetto": "Richiesta lunga per rottamazione automezzo aziendale non utilizzabile",
        "corpo": "Si chiede dismissione, rottamazione, aggiornamento inventario e uscita dal parco mezzi di un automezzo aziendale danneggiato.",
        "expected_docsuite_subject_contains": "Dismissione automezzo",
        "expected_classification_status": "PASS",
        "expected_primary_office": "",
        "expected_warnings": ["Tabella titolo->settore"],
        "expected_exportable": True,
    },
    {
        "id": "DST-002-TITOLO-PADRE",
        "oggetto": "Richiesta amministrativa generica",
        "corpo": "Si trasmette richiesta amministrativa generica senza indicazione di procedimento, ufficio o materia specifica.",
        "expected_docsuite_subject_contains": "Richiesta amministrativa",
        "expected_classification_status": "DA_VERIFICARE",
        "expected_primary_office": "",
        "expected_warnings": ["Classificazione da verificare"],
        "expected_exportable": True,
    },
    {
        "id": "DST-003-ROUTING-DIVERSO-DA-TITOLO",
        "oggetto": "Segnalazione sospetta tossinfezione mensa scolastica",
        "corpo": "Comune segnala sospetta tossinfezione in mensa scolastica, ristorazione collettiva, sopralluoghi, campionamenti e gestore mensa.",
        "expected_docsuite_subject_contains": "tossinfezione",
        "expected_classification_status": "PASS",
        "expected_primary_office": "SIAN",
        "expected_warnings": ["Tabella titolo->settore"],
        "expected_exportable": True,
    },
    {
        "id": "DST-004-ACCESSO-FOIA",
        "oggetto": "Istanza FOIA di accesso civico",
        "corpo": "Istanza di accesso civico generalizzato FOIA su atti amministrativi, pratica protocollata e richiesta riscontro.",
        "expected_docsuite_subject_contains": "accesso documentale",
        "expected_classification_status": "PASS",
        "expected_primary_office": "Protocollo",
        "expected_warnings": ["Tabella titolo->settore"],
        "expected_exportable": True,
    },
    {
        "id": "DST-005-PEC-XML-INCOMPLETO",
        "oggetto": "PEC interoperabilita XML incompleto",
        "corpo": "Messaggio PEC con daticert XML incompleto: usare contenuto testuale come fallback per ricostruzione oggetto e routing.",
        "expected_docsuite_subject_contains": "PEC",
        "expected_classification_status": "DA_VERIFICARE",
        "expected_primary_office": "",
        "expected_warnings": ["PEC/interoperabilita"],
        "expected_exportable": True,
    },
    {
        "id": "DST-006-GDPR-NO-EXPORT",
        "oggetto": "Test blocco GDPR",
        "corpo": "Contiene [NOME_E_COGNOME_NON_OSCURATO], [CODICE_FISCALE_NON_OSCURATO], [EMAIL_PERSONALE_NON_OSCURATA].",
        "expected_docsuite_subject_contains": "Documento",
        "expected_classification_status": "NON_ASSEGNARE",
        "expected_primary_office": "",
        "expected_warnings": ["Non esportare verso DocSuite"],
        "expected_exportable": False,
    },
    {
        "id": "DST-007-COMPETENZA-CONOSCENZA",
        "oggetto": "Chiarimenti procedura di gara con invio per conoscenza",
        "corpo": "Operatore economico chiede chiarimenti di gara su disciplinare e aggiudicazione. Inviare per conoscenza alla Direzione Amministrativa.",
        "expected_docsuite_subject_contains": "procedura di gara",
        "expected_classification_status": "PASS",
        "expected_primary_office": "Provveditorato",
        "expected_warnings": ["Tabella titolo->settore"],
        "expected_exportable": True,
    },
    {
        "id": "DST-008-FASCICOLO-SOLO-HINT",
        "oggetto": "Richiesta collegamento fascicolo procedimento",
        "corpo": "Si richiede collegamento a fascicolo del procedimento amministrativo e aggiornamento della pratica protocollata, senza apertura automatica.",
        "expected_docsuite_subject_contains": "fascicolo",
        "expected_classification_status": "PASS",
        "expected_primary_office": "Protocollo",
        "expected_warnings": ["fascicolazione"],
        "expected_exportable": True,
    },
]


def ensure_docsuite_stress_file() -> Path:
    DOCSUITE_STRESS_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOCSUITE_STRESS_PATH.write_text(
        json.dumps(DEFAULT_DOCSUITE_TESTS, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return DOCSUITE_STRESS_PATH


def _expected_in(value: str, text: str) -> bool:
    if not value:
        return True
    return value.lower() in (text or "").lower()


def _run_one(test: dict[str, Any]) -> dict[str, Any]:
    text = f"Oggetto: {test['oggetto']}\n\n{test['corpo']}"
    pii = scan_pii(text)
    if pii.has_pii:
        result = {
            "ufficio_suggerito": "",
            "score": 0,
            "priorita": "Non assegnare",
            "motivazione": "Elaborazione sospesa per GDPR.",
            "unita_operative": [],
            "priorita_dettaglio": {"motivazione": "GDPR block", "parole_trovate": []},
        }
    else:
        result = classify(text)
    suggestion = build_protocol_suggestion(
        text=text,
        result=result,
        metadata={"oggetto": test["oggetto"], "file_type": "email"},
        source_id=test["id"],
    )
    warnings = validate_docsuite_readiness(suggestion)
    payload = None if suggestion.gdpr.blocked else build_docsuite_payload_preview(suggestion)
    export_paths = export_docsuite_preview(suggestion)
    checks = [
        len(suggestion.suggested_docsuite_subject) <= 180,
        _expected_in(test["expected_docsuite_subject_contains"], suggestion.suggested_docsuite_subject),
        suggestion.classification.status == test["expected_classification_status"],
        _expected_in(test["expected_primary_office"], suggestion.functional_routing.primary_office),
        all(any(expected.lower() in warning.lower() for warning in warnings) for expected in test["expected_warnings"]),
        bool(export_paths["json"]) == bool(test["expected_exportable"]),
    ]
    status = "PASS" if all(checks) else "FAIL"
    return {
        "test_id": test["id"],
        "status": status,
        "expected": {
            "subject_contains": test["expected_docsuite_subject_contains"],
            "classification_status": test["expected_classification_status"],
            "primary_office": test["expected_primary_office"],
            "warnings": test["expected_warnings"],
            "exportable": test["expected_exportable"],
        },
        "actual": {
            "suggested_docsuite_subject": suggestion.suggested_docsuite_subject,
            "classification_status": suggestion.classification.status,
            "primary_office": suggestion.functional_routing.primary_office,
            "warnings": warnings,
            "exportable": bool(export_paths["json"]),
            "payload_preview": payload,
        },
        "reason": "DocSuite preview coerente." if status == "PASS" else "Uno o piu' criteri DST non sono rispettati.",
    }


def run_docsuite_compat_tests() -> dict[str, Any]:
    ensure_docsuite_stress_file()
    tests = json.loads(DOCSUITE_STRESS_PATH.read_text(encoding="utf-8"))
    results = [_run_one(test) for test in tests]
    summary = {
        "total": len(results),
        "pass": sum(1 for row in results if row["status"] == "PASS"),
        "fail": sum(1 for row in results if row["status"] == "FAIL"),
    }
    payload = {
        "executed_at": datetime.now().isoformat(timespec="seconds"),
        "summary": summary,
        "results": results,
    }
    DOCSUITE_RESULTS_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    with DOCSUITE_RESULTS_CSV.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["test_id", "status", "expected", "actual", "reason"])
        writer.writeheader()
        for row in results:
            writer.writerow({
                "test_id": row["test_id"],
                "status": row["status"],
                "expected": json.dumps(row["expected"], ensure_ascii=False),
                "actual": json.dumps(row["actual"], ensure_ascii=False),
                "reason": row["reason"],
            })
    return payload


if __name__ == "__main__":
    print(json.dumps(run_docsuite_compat_tests()["summary"], ensure_ascii=False, indent=2))
