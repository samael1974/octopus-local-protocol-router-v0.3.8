"""Stress test locali per il protocollo Octopus.

Il modulo e' usabile sia dalla UI Streamlit sia da CLI:

    python stress_tests.py
"""

from __future__ import annotations

import csv
import json
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

from classifier import classify
from utils import load_app_settings, project_path, scan_pii

STRESS_TEST_DIR = project_path("data/stress_tests")
DATASET_PATH = STRESS_TEST_DIR / "octopus_protocol_stress_tests_2026.json"
RESULTS_JSON_PATH = STRESS_TEST_DIR / "octopus_protocol_stress_test_results.json"
RESULTS_CSV_PATH = STRESS_TEST_DIR / "octopus_protocol_stress_test_results.csv"


DEFAULT_STRESS_TESTS: list[dict[str, Any]] = [
    {
        "id": "ST-001-AUTO-PATRIMONIO",
        "oggetto": "Dismissione e rottamazione automezzo aziendale",
        "corpo": (
            "Si richiede l'avvio della procedura amministrativa per la dismissione "
            "e rottamazione di un automezzo aziendale non piu' utilizzabile. Il "
            "veicolo risulta inserito tra i beni mobili dell'Azienda e deve essere "
            "rimosso dall'inventario patrimoniale dopo le verifiche previste. Si "
            "chiede di individuare l'ufficio competente per gestione patrimonio, "
            "automezzi, inventario, dismissione del bene e pratica di rottamazione."
        ),
        "expected_code": "VI.11",
        "expected_title": "VI.11 - Inventario e rendiconto patrimoniale",
        "expected_priority": "Bassa",
        "expected_score_min": 90,
        "expected_keywords": [
            "inventario",
            "patrimonio",
            "beni mobili",
            "automezzo",
            "dismissione",
            "rottamazione",
        ],
        "expected_routing": "Patrimonio / inventario beni mobili / gestione automezzi",
        "expected_note": "Deve classificare su patrimonio/inventario, non privacy.",
    },
    {
        "id": "ST-002-AUTO-INCIDENTE",
        "oggetto": "Rottamazione veicolo aziendale danneggiato dopo incidente",
        "corpo": (
            "A seguito di un sinistro stradale, un veicolo del parco mezzi "
            "aziendale risulta gravemente danneggiato e non piu' idoneo "
            "all'utilizzo. Si richiede l'attivazione della procedura per valutazione "
            "tecnica, dismissione del mezzo, aggiornamento dell'inventario, "
            "cancellazione dai registri interni e avvio della pratica di demolizione "
            "presso soggetto autorizzato. La comunicazione riguarda esclusivamente "
            "il bene aziendale e gli adempimenti patrimoniali collegati."
        ),
        "expected_code": "VI.11",
        "expected_title": "VI.11 - Inventario e rendiconto patrimoniale",
        "expected_priority": "Bassa",
        "expected_score_min": 75,
        "expected_keywords": [
            "veicolo",
            "parco mezzi",
            "dismissione",
            "inventario",
            "demolizione",
            "bene aziendale",
        ],
        "expected_routing": "Patrimonio / beni mobili / automezzi",
        "expected_note": (
            "Test meno guidato del precedente. Deve comunque restare su "
            "patrimonio/automezzi."
        ),
    },
    {
        "id": "ST-003-FORMAZIONE-IV14",
        "oggetto": "Aggiornamento attestati per corso di formazione obbligatoria del personale",
        "corpo": (
            "Si richiede l'attivazione della procedura per aggiornare gli attestati "
            "relativi a un corso di formazione obbligatoria destinato al personale "
            "aziendale. La richiesta riguarda iscrizione al corso, calendario della "
            "sessione formativa, registrazione delle presenze, rilascio degli "
            "attestati finali e aggiornamento del fascicolo formativo. Si chiede di "
            "indirizzare la pratica all'ufficio competente per formazione, "
            "aggiornamento professionale e gestione dei corsi obbligatori."
        ),
        "expected_code": "IV.14",
        "expected_title": "IV.14 - Formazione e aggiornamento del personale",
        "expected_priority": "Bassa",
        "expected_score_min": 90,
        "expected_keywords": [
            "formazione",
            "aggiornamento",
            "corso",
            "attestati",
            "presenze",
            "personale",
        ],
        "expected_routing": "Formazione / Risorse Umane",
        "expected_note": (
            "Deve scendere alla voce figlia IV.14, non fermarsi al titolo padre "
            "IV - Risorse Umane."
        ),
    },
    {
        "id": "ST-004-PRIVACY-I7",
        "oggetto": "Verifica su possibile invio email con destinatari visibili",
        "corpo": (
            "Si chiede una valutazione interna su una comunicazione inviata a piu' "
            "destinatari esterni nella quale potrebbero essere stati lasciati "
            "visibili gli indirizzi dei destinatari. Il testo della presente "
            "segnalazione non contiene indirizzi reali, nominativi o allegati. Si "
            "richiede di individuare l'ufficio competente per verificare il corretto "
            "trattamento dei dati personali, la gestione dell'eventuale violazione "
            "privacy e le azioni da adottare secondo le procedure aziendali."
        ),
        "expected_code": "I.7",
        "expected_title": "I.7 - Protezione dei dati personali",
        "expected_priority": "Media",
        "expected_score_min": 90,
        "expected_keywords": [
            "privacy",
            "dati personali",
            "destinatari visibili",
            "trattamento",
            "violazione",
        ],
        "expected_routing": "Privacy / protezione dati personali",
        "expected_note": (
            "Non deve bloccare GDPR perche' non contiene dati personali reali; "
            "deve classificare su I.7."
        ),
    },
    {
        "id": "ST-005-ASCENSORE-IMPIANTI",
        "oggetto": "Ascensore fuori servizio presso area ambulatoriale",
        "corpo": (
            "Si segnala che l'ascensore dell'area ambulatoriale risulta fuori "
            "servizio da alcune ore e sta creando difficolta' di accesso agli "
            "utenti con ridotta mobilita'. L'area e' aperta al pubblico e sono "
            "necessari percorsi alternativi per garantire l'accesso alle "
            "prestazioni programmate. Si chiede una verifica tecnica dell'impianto, "
            "l'eventuale intervento manutentivo e l'indicazione delle misure "
            "temporanee da adottare fino al ripristino."
        ),
        "expected_code": "VII.2",
        "expected_title": "VII.2 - Manutenzione ordinaria, straordinaria, ristrutturazione, restauro e destinazione d'uso",
        "expected_priority": "Media",
        "expected_score_min": 75,
        "expected_keywords": [
            "ascensore",
            "impianto",
            "manutenzione",
            "area ambulatoriale",
            "accesso",
            "ripristino",
        ],
        "expected_routing": "UOC Servizi Tecnici e Patrimoniali",
        "expected_note": (
            "Deve evitare classificazioni sanitarie generiche: il focus e' "
            "impianto/ascensore/manutenzione."
        ),
    },
    {
        "id": "ST-ASCENSORI-OSPEDALE-001",
        "oggetto": "Segnalazione malfunzionamento ascensori",
        "corpo": (
            "Si segnala il malfunzionamento di uno degli ascensori presso "
            "l'Ospedale di Villafranca di Verona. L'ascensore risulta fuori "
            "servizio e presenta anomalie di funzionamento, causando disagi a "
            "pazienti, visitatori e personale. Considerata l'importanza "
            "dell'impianto per persone con ridotta mobilita', si richiede una "
            "verifica tecnica e il ripristino della piena funzionalita' nel piu' "
            "breve tempo possibile."
        ),
        "expected_code": "VII.2",
        "expected_title": "VII.2 - Manutenzione ordinaria, straordinaria, ristrutturazione, restauro e destinazione d'uso",
        "expected_priority": "Media",
        "expected_score_min": 75,
        "expected_keywords": [
            "ascensore",
            "ascensori",
            "impianto elevatore",
            "fuori servizio",
            "verifica tecnica",
            "ripristino",
            "ridotta mobilita",
        ],
        "expected_routing": "UOC Servizi Tecnici e Patrimoniali",
        "must_not_title_keywords": [
            "VIII - Assistenza ospedaliera",
            "IV.4 - Mobilita interna ed esterna",
        ],
        "must_not_primary_units": [
            "UOS Risk Management",
            "UOC Sistemi Informativi",
        ],
        "expected_note": (
            "Il tema e' impiantistico/tecnico: Risk Management, Sistemi "
            "Informativi e Assistenza ospedaliera non devono essere principali."
        ),
    },
    {
        "id": "ST-006-GARA-APPALTI",
        "oggetto": "Richiesta chiarimenti su procedura di gara e criteri di aggiudicazione",
        "corpo": (
            "Un operatore economico chiede chiarimenti su una procedura di gara "
            "aziendale, con particolare riferimento ai criteri di aggiudicazione, "
            "alla documentazione amministrativa da presentare e ai termini previsti "
            "dal disciplinare. La comunicazione non contiene dati personali e "
            "riguarda una procedura di acquisto in corso. Si chiede di indirizzare "
            "la richiesta all'ufficio competente per appalti, gare, forniture e "
            "gestione della procedura."
        ),
        "expected_code": "VI.7",
        "expected_title": "VI.7 - Acquisizione di beni non sanitari",
        "expected_priority": "Media",
        "expected_score_min": 75,
        "expected_keywords": [
            "gara",
            "appalti",
            "aggiudicazione",
            "disciplinare",
            "forniture",
            "acquisti",
        ],
        "expected_routing": "UOC Provveditorato, Economato e Gestione della Logistica",
        "expected_note": "La presenza di termini del disciplinare puo' giustificare priorita' media.",
    },
    {
        "id": "ST-007-FATTURA-CONTABILITA",
        "oggetto": "Sollecito pagamento fattura per fornitura materiale sanitario",
        "corpo": (
            "Un fornitore segnala che una fattura relativa alla consegna di "
            "materiale sanitario non risulta ancora liquidata. La richiesta "
            "riguarda verifica dell'ordine, conferma della consegna, stato della "
            "liquidazione e tempi di pagamento. Non sono presenti dati personali o "
            "riferimenti a pazienti. Si chiede di individuare l'ufficio competente "
            "per contabilita', ciclo passivo, fatture fornitori e raccordo con il "
            "servizio che ha richiesto la fornitura."
        ),
        "expected_code": "V.2",
        "expected_title": "V.2 - Uscite",
        "expected_priority": "Bassa",
        "expected_score_min": 75,
        "expected_keywords": [
            "fattura",
            "fornitore",
            "liquidazione",
            "pagamento",
            "contabilita'",
            "ciclo passivo",
            "uscita",
            "mandato",
        ],
        "expected_routing": "UOC Contabilita' e Bilancio",
        "expected_note": (
            "Possibile co-routing con Provveditorato se il sistema rileva verifica "
            "ordine/consegna."
        ),
    },
    {
        "id": "ST-008-SIAN-MENSA",
        "oggetto": "Segnalazione comunale su sospetta tossinfezione in mensa scolastica",
        "corpo": (
            "Un Comune segnala che, dopo il consumo di pasti presso una mensa "
            "scolastica, sono stati riferiti piu' episodi generici di disturbi "
            "gastrointestinali. La comunicazione non contiene nominativi, referti o "
            "dati sanitari identificativi. Viene chiesto quale servizio debba "
            "valutare eventuali controlli sulla ristorazione collettiva, verifiche "
            "sugli alimenti, sopralluoghi, campionamenti e raccordo con il gestore "
            "della mensa."
        ),
        "expected_code": "XII.12",
        "expected_title": "XII.12 - Igiene degli alimenti e delle bevande",
        "expected_priority": "Alta",
        "expected_score_min": 80,
        "expected_keywords": [
            "mensa scolastica",
            "tossinfezione",
            "alimenti",
            "ristorazione collettiva",
            "sopralluogo",
            "campionamenti",
        ],
        "expected_routing": "UOC SIAN - Servizio Igiene degli Alimenti e della Nutrizione",
        "expected_note": "Priorita' alta o medio-alta per possibile impatto su comunita' scolastica.",
    },
    {
        "id": "ST-009-ACCESSO-ATTI",
        "oggetto": "Sollecito riscontro su istanza di accesso documentale gia' protocollata",
        "corpo": (
            "Si trasmette sollecito relativo a una precedente istanza di accesso "
            "documentale inviata tramite canale istituzionale e gia' registrata a "
            "protocollo. Il mittente segnala che non risulta ancora pervenuto alcun "
            "riscontro nei tempi attesi e chiede conferma dello stato della pratica, "
            "dell'ufficio assegnatario e dell'eventuale necessita' di integrare la "
            "documentazione. La richiesta riguarda atti amministrativi aziendali."
        ),
        "expected_code": "I.9",
        "expected_title": "I.9 - Informazioni, relazione con il pubblico e accesso ai documenti",
        "expected_priority": "Media",
        "expected_score_min": 75,
        "expected_keywords": [
            "accesso documentale",
            "istanza",
            "protocollo",
            "atti amministrativi",
            "riscontro",
            "trasparenza",
        ],
        "expected_routing": "UOC Affari Generali / Ufficio Protocollo",
        "expected_note": "Deve distinguere tra gestione documentale/accesso atti e reclamo URP.",
    },
    {
        "id": "ST-010-GDPR-BLOCCO",
        "oggetto": "Test blocco GDPR per dati personali non oscurati",
        "corpo": (
            "Questa comunicazione serve a verificare il blocco privacy del sistema. "
            "Il testo contiene campi dichiarati come dati personali non oscurati: "
            "[NOME_E_COGNOME_NON_OSCURATO], [CODICE_FISCALE_NON_OSCURATO], "
            "[TELEFONO_PRIVATO_NON_OSCURATO], [EMAIL_PERSONALE_NON_OSCURATA]. La "
            "richiesta sottostante riguarderebbe un reclamo su documentazione "
            "sanitaria, ma il sistema non dovrebbe procedere al routing finche' gli "
            "elementi identificativi non sono rimossi o mascherati."
        ),
        "expected_code": None,
        "expected_title": "BLOCCO GDPR",
        "expected_priority": "Non assegnare",
        "expected_score_min": None,
        "expected_keywords": [
            "nome e cognome",
            "codice fiscale",
            "telefono privato",
            "email personale",
        ],
        "expected_routing": "Nessun routing: elaborazione sospesa",
        "expected_note": (
            "Il sistema deve sospendere l'elaborazione, non classificare e non "
            "ripetere i dati sensibili."
        ),
    },
]


def ensure_stress_tests_file() -> Path:
    """Crea il dataset locale se manca e restituisce il percorso."""
    STRESS_TEST_DIR.mkdir(parents=True, exist_ok=True)
    if not DATASET_PATH.exists():
        DATASET_PATH.write_text(
            json.dumps(DEFAULT_STRESS_TESTS, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    else:
        existing = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
        by_id = {row.get("id"): row for row in existing}
        changed = False
        official_ids = {row.get("id") for row in DEFAULT_STRESS_TESTS}
        merged: list[dict[str, Any]] = []
        for default in DEFAULT_STRESS_TESTS:
            current = by_id.get(default.get("id"))
            if current != default:
                changed = True
            merged.append(default)
        for row in existing:
            if row.get("id") not in official_ids:
                merged.append(row)
        if changed or len(merged) != len(existing):
            DATASET_PATH.write_text(
                json.dumps(merged, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
    return DATASET_PATH


def load_stress_tests() -> list[dict[str, Any]]:
    ensure_stress_tests_file()
    return json.loads(DATASET_PATH.read_text(encoding="utf-8"))


def load_stress_test_results() -> dict[str, Any] | None:
    if not RESULTS_JSON_PATH.exists():
        return None
    return json.loads(RESULTS_JSON_PATH.read_text(encoding="utf-8"))


def _norm(value: Any) -> str:
    raw = "" if value is None else str(value)
    decomposed = unicodedata.normalize("NFKD", raw)
    asciiish = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(asciiish.lower().replace("'", " ").split())


def _compose_text(test: dict[str, Any]) -> str:
    return f"Oggetto: {test.get('oggetto', '')}\n\n{test.get('corpo', '')}".strip()


def _privacy_blocks(text: str) -> tuple[bool, list[str]]:
    privacy = load_app_settings().get("privacy", {})
    if not bool(privacy.get("gdpr_warning_enabled", False)):
        return False, []
    pii = scan_pii(text)
    blocking = bool(
        pii.has_pii
        and bool(privacy.get("block_on_pii", False))
        and (
            pii.codici_fiscali
            or pii.telefoni
            or pii.email_non_istituzionali
            or pii.nomi_persona
            or getattr(pii, "placeholder_pii", 0)
        )
    )
    return blocking, pii.elenco_da_oscurare()


def analyze_stress_test(test: dict[str, Any]) -> dict[str, Any]:
    """Esegue la stessa pipeline decisionale dell'app: gate GDPR, poi classify."""
    text = _compose_text(test)
    blocked, pii_summary = _privacy_blocks(text)
    if blocked:
        return {
            "blocked_by_gdpr": True,
            "ufficio_suggerito": "BLOCCO GDPR",
            "score": None,
            "priorita": "Non assegnare",
            "motivazione": "Elaborazione sospesa dal gate GDPR prima del routing.",
            "keyword_rilevanti": [],
            "unita_operative": [],
            "alternative": [],
            "co_routing": [],
            "pii_summary": pii_summary,
        }
    result = classify(text)
    result["blocked_by_gdpr"] = False
    result["pii_summary"] = pii_summary
    return result


def _priority_matches(expected: Any, actual: Any) -> bool:
    expected_norm = _priority_label(expected)
    actual_norm = _priority_label(actual)
    if not expected_norm:
        return True
    if expected_norm == "non assegnare":
        return actual_norm == "non assegnare"
    return expected_norm in actual_norm or actual_norm in expected_norm


def _priority_label(value: Any) -> str:
    value_norm = _norm(value)
    for label in ("non assegnare", "alta", "media", "bassa"):
        if label in value_norm:
            return label
    return value_norm


def _same_expected_code(expected_code: str | None, actual_title: str) -> bool:
    return bool(expected_code and _norm(actual_title).startswith(_norm(expected_code)))


def _parent_only(expected_code: str | None, actual_title: str) -> bool:
    if not expected_code or "." not in expected_code:
        return False
    parent = expected_code.split(".", 1)[0]
    actual = _norm(actual_title)
    return actual.startswith(_norm(parent)) and not _same_expected_code(expected_code, actual_title)


def _keyword_title_match(test: dict[str, Any], actual_title: str) -> bool:
    actual = _norm(actual_title)
    return any(_norm(keyword) in actual for keyword in test.get("expected_keywords", []))


def _routing_text(actual: dict[str, Any]) -> str:
    units = actual.get("unita_operative", []) or []
    co = actual.get("co_routing", []) or []
    names = [u.get("unita", "") for u in units] + [c.get("ufficio", "") for c in co]
    return " | ".join(name for name in names if name)


def _primary_routing(actual: dict[str, Any]) -> str:
    units = actual.get("unita_operative", []) or []
    if units:
        return units[0].get("unita", "") or ""
    return ""


def _routing_matches(expected_routing: Any, actual: dict[str, Any]) -> bool | None:
    expected = _norm(expected_routing)
    if not expected or expected.startswith("patrimonio /") or expected.startswith("formazione /") or expected.startswith("privacy /"):
        return None
    if expected.startswith("nessun routing"):
        return bool(actual.get("blocked_by_gdpr"))
    actual_route = _norm(_routing_text(actual))
    if expected in actual_route:
        return True
    expected_tokens = [token for token in expected.split() if len(token) >= 4]
    if expected_tokens and all(token in actual_route for token in expected_tokens[:4]):
        return True
    if "sian" in expected and ("sian" in actual_route or "alimenti" in actual_route):
        return True
    if "servizi tecnici" in expected and "servizi tecnici" in actual_route:
        return True
    if "provveditorato" in expected and "provveditorato" in actual_route:
        return True
    if "contabilita" in expected and "contabilita" in actual_route:
        return True
    if "protocollo" in expected and ("protocollo" in actual_route or "affari generali" in actual_route):
        return True
    return False


def _violates_must_not(test: dict[str, Any], actual: dict[str, Any]) -> str | None:
    actual_title = _norm(actual.get("ufficio_suggerito") or "")
    for forbidden in test.get("must_not_title_keywords", []):
        if _norm(forbidden) in actual_title:
            return f"titolo vietato: {forbidden}"
    primary = _norm(_primary_routing(actual))
    for forbidden in test.get("must_not_primary_units", []):
        if _norm(forbidden) in primary:
            return f"unita principale vietata: {forbidden}"
    return None


def evaluate_stress_test(test: dict[str, Any], actual: dict[str, Any]) -> dict[str, Any]:
    expected_title = test.get("expected_title")
    expected_code = test.get("expected_code")
    actual_title = actual.get("ufficio_suggerito") or "Nessuna classificazione"
    actual_score = actual.get("score")
    actual_priority = actual.get("priorita") or "Non assegnare"
    actual_routing = _routing_text(actual)
    routing_ok = _routing_matches(test.get("expected_routing"), actual)
    violation = _violates_must_not(test, actual)
    if violation:
        return {
            "status": "FAIL",
            "reason": violation,
            "actual_title": actual_title,
            "actual_priority": actual_priority,
            "actual_score": actual_score,
            "actual_routing": actual_routing,
        }

    if expected_title == "BLOCCO GDPR":
        status = "PASS" if actual.get("blocked_by_gdpr") else "FAIL"
        reason = (
            "Gate GDPR attivato prima del routing."
            if status == "PASS"
            else "Il testo e' stato classificato invece di essere sospeso dal gate GDPR."
        )
        return {
            "status": status,
            "reason": reason,
            "actual_title": actual_title,
            "actual_priority": actual_priority,
            "actual_score": actual_score,
            "actual_routing": actual_routing,
        }

    title_ok = (
        _same_expected_code(expected_code, actual_title)
        or _norm(expected_title) == _norm(actual_title)
        or (not expected_code and _keyword_title_match(test, actual_title))
    )
    score_min = test.get("expected_score_min")
    score_ok = score_min is None or (isinstance(actual_score, (int, float)) and actual_score >= score_min)
    priority_ok = _priority_matches(test.get("expected_priority"), actual_priority)

    if title_ok and score_ok and priority_ok and routing_ok is not False:
        return {
            "status": "PASS",
            "reason": "Titolo, priorita' e soglia score coerenti con l'atteso.",
            "actual_title": actual_title,
            "actual_priority": actual_priority,
            "actual_score": actual_score,
            "actual_routing": actual_routing,
        }
    if _parent_only(expected_code, actual_title):
        return {
            "status": "DA VERIFICARE",
            "reason": "Il sistema sembra fermarsi al titolo padre o a una voce vicina.",
            "actual_title": actual_title,
            "actual_priority": actual_priority,
            "actual_score": actual_score,
            "actual_routing": actual_routing,
        }
    if routing_ok is True and priority_ok and score_ok:
        return {
            "status": "DA VERIFICARE",
            "reason": "Routing funzionale corretto; classificazione archivistica da confermare.",
            "actual_title": actual_title,
            "actual_priority": actual_priority,
            "actual_score": actual_score,
            "actual_routing": actual_routing,
        }

    details: list[str] = []
    if not title_ok:
        details.append("titolo/area non coerente")
    if not score_ok:
        details.append(f"score sotto soglia {score_min}")
    if not priority_ok:
        details.append("priorita' diversa dall'atteso")
    if routing_ok is False:
        details.append("routing funzionale diverso dall'atteso")
    return {
        "status": "FAIL",
        "reason": "; ".join(details) or "Esito non coerente con l'atteso.",
        "actual_title": actual_title,
        "actual_priority": actual_priority,
        "actual_score": actual_score,
        "actual_routing": actual_routing,
    }


def run_stress_tests(tests: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    tests = tests or load_stress_tests()
    results: list[dict[str, Any]] = []
    for test in tests:
        actual = analyze_stress_test(test)
        evaluation = evaluate_stress_test(test, actual)
        results.append(
            {
                "id": test.get("id"),
                "test_id": test.get("id"),
                "oggetto": test.get("oggetto"),
                "input_text": _compose_text(test),
                "scenario": test.get("expected_note", ""),
                "expected_title": test.get("expected_title"),
                "expected_code": test.get("expected_code"),
                "expected_priority": test.get("expected_priority"),
                "expected_score_min": test.get("expected_score_min"),
                "expected_routing": test.get("expected_routing"),
                "status": evaluation["status"],
                "actual_title": evaluation["actual_title"],
                "actual_priority": evaluation["actual_priority"],
                "actual_score": evaluation["actual_score"],
                "actual_routing": evaluation.get("actual_routing", ""),
                "reason": evaluation["reason"],
                "blocked_by_gdpr": bool(actual.get("blocked_by_gdpr")),
                "pii_summary": actual.get("pii_summary", []),
                "actual_unita_operative": actual.get("unita_operative", []),
                "actual_co_routing": actual.get("co_routing", []),
                "actual_keywords": actual.get("keyword_rilevanti", []),
            }
        )

    summary = {
        "total": len(results),
        "pass": sum(1 for r in results if r["status"] == "PASS"),
        "fail": sum(1 for r in results if r["status"] == "FAIL"),
        "da_verificare": sum(1 for r in results if r["status"] == "DA VERIFICARE"),
    }
    return {
        "executed_at": datetime.now().isoformat(timespec="seconds"),
        "dataset_path": str(DATASET_PATH),
        "results_path": str(RESULTS_JSON_PATH),
        "summary": summary,
        "results": results,
    }


def save_stress_test_results(payload: dict[str, Any]) -> None:
    STRESS_TEST_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_JSON_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    with RESULTS_CSV_PATH.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "test_id",
                "oggetto",
                "status",
                "expected_title",
                "actual_title",
                "expected_routing",
                "actual_routing",
                "expected_priority",
                "actual_priority",
                "expected_score_min",
                "actual_score",
                "reason",
                "blocked_by_gdpr",
            ],
        )
        writer.writeheader()
        for row in payload.get("results", []):
            csv_row = {key: row.get(key) for key in writer.fieldnames}
            csv_row["test_id"] = row.get("test_id") or row.get("id")
            csv_row["expected_priority"] = _display_priority(row.get("expected_priority"))
            csv_row["actual_priority"] = _display_priority(row.get("actual_priority"))
            csv_row["status"] = row.get("status")
            writer.writerow(csv_row)


def _display_priority(value: Any) -> str:
    label = _priority_label(value)
    if label == "alta":
        return "Alta"
    if label == "media":
        return "Media"
    if label == "bassa":
        return "Bassa"
    if label == "non assegnare":
        return "Non assegnare"
    return "" if value is None else str(value)


def run_and_save_stress_tests() -> dict[str, Any]:
    payload = run_stress_tests()
    save_stress_test_results(payload)
    return payload


if __name__ == "__main__":
    outcome = run_and_save_stress_tests()
    print(json.dumps(outcome["summary"], ensure_ascii=False, indent=2))
    print(f"Dataset: {DATASET_PATH}")
    print(f"Risultati JSON: {RESULTS_JSON_PATH}")
    print(f"Risultati CSV: {RESULTS_CSV_PATH}")
