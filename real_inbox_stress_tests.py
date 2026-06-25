"""Stress test derivati da screenshot di inbox reale, ma anonimizzati.

Non trascrive dati personali dagli screenshot. I casi sotto conservano solo la
tipologia documentale/organizzativa osservata e usano testi sintetici.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from incoming_mail_stress_tests import _run_one, validate_dataset_privacy
from utils import project_path

BATCH_ID = "real-inbox-derived-anonymized-2026"
DATASET_PATH = project_path("data/stress_tests/octopus_real_inbox_derived_anonymized_2026.json")
RESULTS_DIR = project_path("data/stress_tests/results")
RESULTS_JSON_PATH = RESULTS_DIR / "octopus_real_inbox_derived_anonymized_2026_results.json"
RESULTS_CSV_PATH = RESULTS_DIR / "octopus_real_inbox_derived_anonymized_2026_results.csv"


def _test(
    test_id: str,
    oggetto: str,
    corpo: str,
    expected_title: str,
    expected_priority: str,
    primary_office: str,
    subject_contains: list[str],
    *,
    expected_code: str | None = None,
    score_min: int | None = 70,
    docsuite_status: str = "DA_VERIFICARE",
    exportable: bool = True,
    gdpr_block: bool = False,
    keywords: list[str] | None = None,
    note: str = "",
) -> dict[str, Any]:
    return {
        "id": test_id,
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": oggetto,
        "corpo": corpo,
        "expected_code": expected_code,
        "expected_title": expected_title,
        "expected_priority": expected_priority,
        "expected_score_min": score_min,
        "expected_keywords": keywords or subject_contains,
        "expected_routing": {
            "primary_office": primary_office,
            "secondary_offices": [],
            "routing_type": "non_assegnare" if gdpr_block else "competenza",
        },
        "expected_docsuite": {
            "subject_contains": subject_contains,
            "classification_status": "NON_ASSEGNARE" if gdpr_block else docsuite_status,
            "exportable": exportable,
            "warnings_expected": ["Non esportare verso DocSuite"] if gdpr_block else ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": gdpr_block,
        "expected_note": note,
    }


DEFAULT_REAL_INBOX_TESTS: list[dict[str, Any]] = [
    _test(
        "RI-001-UVMD-DOMANDA-ACCESSO",
        "Richiesta protocollo domanda UVMD per accesso ai servizi",
        "Si trasmette domanda UVMD per accesso ai servizi territoriali e valutazione multidimensionale. "
        "La richiesta e' riferita a un assistito indicato solo tramite placeholder nel modulo allegato, non "
        "riportato nel testo della mail. Si chiede protocollo in ingresso, assegnazione alla funzione competente "
        "per disabilita' e non autosufficienza e verifica del corretto percorso distrettuale. Il testo contiene "
        "solo indicazioni generiche su progetto assistenziale, rete dei servizi, valutazione e possibile setting.",
        "Disabilita e non autosufficienza / UVMD",
        "Media",
        "UOC Disabilita e Non Autosufficienza",
        ["UVMD", "accesso ai servizi"],
        keywords=["UVMD", "accesso ai servizi", "valutazione multidimensionale", "non autosufficienza"],
    ),
    _test(
        "RI-002-SVAMA-SOCIALE",
        "Richiesta UVMD e scheda SVAMA sociale",
        "Si inoltra documentazione amministrativa per richiesta UVMD con riferimento a scheda SVAMA sociale. "
        "La comunicazione chiede la protocollazione della domanda e l'assegnazione alla struttura distrettuale "
        "competente per il percorso socio-sanitario. Non sono indicati nominativi reali nel testo sintetico; gli "
        "eventuali dati personali sono considerati presenti solo negli allegati e devono essere verificati "
        "dall'operatore prima di ogni esportazione o inserimento definitivo.",
        "Disabilita e non autosufficienza / SVAMA",
        "Media",
        "UOC Disabilita e Non Autosufficienza",
        ["UVMD", "SVAMA"],
        keywords=["UVMD", "SVAMA", "sociale", "distretto"],
    ),
    _test(
        "RI-003-CERTIFICAZIONI-SCOLASTICHE",
        "Richiesta certificazioni scolastiche per minore",
        "Si chiede la protocollazione di una richiesta relativa a certificazioni scolastiche per minore. "
        "Il testo della mail e' stato anonimizzato e non contiene nome, cognome, codice fiscale o diagnosi. "
        "La pratica riguarda l'individuazione della struttura competente per la gestione della certificazione, "
        "il raccordo con la famiglia e la verifica della documentazione allegata. Trattandosi di ambito minori, "
        "la classificazione e il routing devono essere controllati con attenzione dall'operatore.",
        "Certificazioni scolastiche / minori",
        "Media",
        "UOC Cure Primarie",
        ["certificazioni scolastiche", "minore"],
        keywords=["certificazioni scolastiche", "minore", "documentazione"],
    ),
    _test(
        "RI-004-SOSTITUZIONE-MMG",
        "Sostituzione medico di medicina generale",
        "Si richiede la protocollazione di una comunicazione relativa alla sostituzione temporanea di un medico "
        "di medicina generale convenzionato. La mail contiene richiesta di assegnazione alla funzione competente "
        "per medicina convenzionata, verifica del periodo di sostituzione, gestione del rapporto convenzionale e "
        "raccordo con la segreteria territoriale. Non sono riportati dati personali reali nel testo sintetico.",
        "Medicina convenzionata / MMG",
        "Bassa",
        "UOS Medicina Convenzionata",
        ["sostituzione", "MMG"],
        keywords=["MMG", "medicina convenzionata", "sostituzione"],
    ),
    _test(
        "RI-005-PROROGA-PEDIATRA",
        "Proroga incarico pediatra di libera scelta",
        "Si chiede di protocollare una richiesta di proroga relativa a pediatra di libera scelta, con assegnazione "
        "al distretto competente e alla funzione di medicina convenzionata. Il messaggio riguarda rapporto "
        "convenzionale, continuita' assistenziale pediatrica, decorrenza amministrativa e verifica degli atti "
        "allegati. Il testo e' anonimizzato e non contiene dati identificativi di assistiti o professionisti.",
        "Medicina convenzionata / pediatria",
        "Bassa",
        "UOS Medicina Convenzionata",
        ["proroga", "pediatra"],
        keywords=["pediatra", "proroga", "medicina convenzionata"],
    ),
    _test(
        "RI-006-DOCUMENTAZIONE-DIPLOMA-MMG",
        "Invio documentazione diploma medico di medicina generale",
        "Si trasmette documentazione relativa a diploma in medicina generale e si chiede protocollazione in "
        "ingresso. La richiesta riguarda verifica formale degli allegati, aggiornamento della posizione "
        "professionale e possibile raccordo con medicina convenzionata. Non sono presenti nomi reali, indirizzi "
        "mail o telefoni nel testo sintetico. L'operatore deve distinguere tra formazione, gestione professionisti "
        "convenzionati e fascicolo amministrativo.",
        "Medicina convenzionata / documentazione professionale",
        "Bassa",
        "UOS Medicina Convenzionata",
        ["diploma", "medicina generale"],
        keywords=["diploma", "medicina generale", "medicina convenzionata"],
    ),
    _test(
        "RI-007-RIMBORSO-PRATICHE-ESTERO",
        "Richiesta rimborso assistenza sanitaria estero",
        "Si inoltra richiesta di rimborso per prestazione sanitaria fruita all'estero, con allegati amministrativi "
        "da verificare. Il testo e' stato depurato da nominativi, date di nascita, codici fiscali e riferimenti "
        "identificativi. La pratica richiede protocollazione, classificazione corretta e assegnazione all'ufficio "
        "competente per pratiche estero, assistenza indiretta o rimborsi sanitari internazionali.",
        "Pratiche estero / rimborsi sanitari",
        "Media",
        "Ufficio Pratiche Estero",
        ["rimborso", "estero"],
        keywords=["rimborso", "estero", "assistenza sanitaria estero"],
    ),
    _test(
        "RI-008-DOCUMENTAZIONE-SANITARIA-DECESSO",
        "Richiesta documentazione sanitaria per decesso",
        "Si chiede il rilascio o la gestione di documentazione sanitaria relativa a decesso, senza riportare nel "
        "testo dati identificativi della persona o dei familiari. La richiesta deve essere protocollata e assegnata "
        "alla funzione competente per documentazione sanitaria o cartelle cliniche, con attenzione al regime di "
        "accesso, agli aventi diritto e alla verifica degli allegati. La pratica non deve essere trasformata in "
        "routing clinico generico.",
        "Documentazione sanitaria / cartelle cliniche",
        "Media",
        "Ufficio Documentazione Sanitaria",
        ["documentazione sanitaria", "decesso"],
        keywords=["documentazione sanitaria", "decesso", "cartelle cliniche"],
    ),
    _test(
        "RI-009-FATTURA-COPIA",
        "Richiesta copia fattura relativa a prestazione",
        "Si richiede copia di una fattura relativa a prestazione gia' eseguita e si chiede indicazione del corretto "
        "canale amministrativo. Il testo non contiene dati personali reali ne' riferimenti clinici. La pratica "
        "riguarda fatturazione, pagamento, quietanza o copia contabile, e deve essere indirizzata alla contabilita' "
        "o alla funzione amministrativa competente, senza alzare la priorita' in assenza di diffida o scadenze.",
        "Fatturazione / contabilita",
        "Bassa",
        "UOC Contabilita e Bilancio",
        ["copia", "fattura"],
        expected_code="V.2",
        docsuite_status="PASS",
        keywords=["fattura", "copia fattura", "contabilita"],
    ),
    _test(
        "RI-010-ANAGRAFICA-FORNITORE",
        "Modulo inserimento anagrafica nuovo fornitore",
        "Si trasmette modulo per inserimento anagrafica di un nuovo fornitore, con richiesta di protocollazione e "
        "assegnazione all'ufficio competente. Il testo sintetico non riporta denominazioni reali, IBAN, email o "
        "codici fiscali. La pratica riguarda qualificazione amministrativa del fornitore, ciclo acquisti, eventuale "
        "raccordo con contabilita' e controllo della documentazione allegata prima della registrazione nei sistemi.",
        "Fornitori / acquisti / anagrafica",
        "Bassa",
        "UOC Provveditorato, Economato e Gestione della Logistica",
        ["anagrafica", "fornitore"],
        keywords=["fornitore", "anagrafica", "acquisti"],
    ),
    _test(
        "RI-011-CANDIDATURA-CONCORSO",
        "Candidatura e documenti per procedura concorsuale",
        "Si trasmette documentazione per candidatura a procedura concorsuale o selettiva aziendale, chiedendo "
        "protocollazione e assegnazione all'area giuridica del personale. Il testo e' anonimizzato e non contiene "
        "dati personali del candidato. La classificazione deve distinguere concorsi, assunzioni e gestione risorse "
        "umane da generiche comunicazioni amministrative o marketing.",
        "Concorsi / assunzioni / risorse umane",
        "Bassa",
        "UOC Gestione Risorse Umane",
        ["candidatura", "concorso"],
        keywords=["candidatura", "concorso", "risorse umane"],
    ),
    _test(
        "RI-012-DIMISSIONI-CONSERVAZIONE-POSTO",
        "Dimissioni con conservazione del posto",
        "Si comunica l'intenzione di rassegnare dimissioni con richiesta di conservazione del posto nei termini "
        "previsti dalla procedura amministrativa. Il testo non contiene nominativi reali o matricole. La pratica "
        "richiede protocollazione e assegnazione alla gestione risorse umane per valutazione giuridica, decorrenze, "
        "effetti sul rapporto di lavoro e conservazione della posizione.",
        "Rapporto di lavoro / dimissioni",
        "Media",
        "UOC Gestione Risorse Umane",
        ["dimissioni", "conservazione del posto"],
        keywords=["dimissioni", "conservazione del posto", "rapporto di lavoro"],
    ),
    _test(
        "RI-013-TRASFERIMENTO-MOBILITA",
        "Richiesta trasferimento o mobilita interna",
        "Si chiede la protocollazione di una richiesta di trasferimento o mobilita' interna tra sedi aziendali. "
        "La comunicazione riguarda rapporto di lavoro, sede di assegnazione, criteri amministrativi e iter di "
        "valutazione della domanda. Il testo non contiene dati personali reali. Deve essere distinta dai falsi "
        "amici legati alla mobilita fisica degli utenti, ascensori o accessibilita degli edifici.",
        "Mobilita interna ed esterna del personale",
        "Bassa",
        "UOC Gestione Risorse Umane",
        ["trasferimento", "mobilita"],
        expected_code="IV.4",
        docsuite_status="PASS",
        keywords=["trasferimento", "mobilita interna", "personale"],
    ),
    _test(
        "RI-014-FONDO-PREVIDENZA",
        "Variazione aliquota fondo previdenziale",
        "Si chiede la protocollazione di una comunicazione relativa a variazione dell'aliquota di contribuzione a "
        "un fondo previdenziale complementare. Il testo sintetico non riporta nominativi, matricole o importi. "
        "La pratica riguarda gestione giuridica ed economica del personale, previdenza, trattenute e aggiornamento "
        "della posizione amministrativa del dipendente.",
        "Personale / previdenza / trattamento economico",
        "Bassa",
        "UOC Gestione Risorse Umane",
        ["fondo previdenziale", "aliquota"],
        keywords=["previdenza", "aliquota", "personale"],
    ),
    _test(
        "RI-015-CONGEDO-PARENTALE",
        "Richiesta congedo parentale",
        "Si trasmette richiesta di congedo parentale con allegata modulistica, chiedendo protocollazione e "
        "assegnazione all'ufficio competente. Il testo non contiene dati personali reali, date di nascita o dati "
        "del minore. La pratica riguarda assenze, congedi, rapporto di lavoro e gestione amministrativa del "
        "personale. Il routing non deve andare a servizi sanitari o consultori se il tema e' solo giuslavoristico.",
        "Personale / congedi e assenze",
        "Bassa",
        "UOC Gestione Risorse Umane",
        ["congedo parentale"],
        keywords=["congedo parentale", "assenze", "personale"],
    ),
    _test(
        "RI-016-MALATTIA-FIGLIO",
        "Richiesta assenza per malattia figlio",
        "Si invia modulo per assenza collegata a malattia del figlio, chiedendo protocollazione della pratica e "
        "assegnazione alla gestione del personale. Nel testo sintetico non sono presenti nominativi, diagnosi o "
        "allegati sanitari. La richiesta deve essere trattata come gestione assenze e non come pratica clinica, "
        "salvo controllo documentale degli allegati da parte dell'ufficio competente.",
        "Personale / assenze",
        "Bassa",
        "UOC Gestione Risorse Umane",
        ["malattia figlio", "assenza"],
        keywords=["malattia figlio", "assenza", "personale"],
    ),
    _test(
        "RI-017-CONTROLLI-PRENATALI",
        "Permesso retribuito per controlli prenatali",
        "Si trasmette richiesta di permesso retribuito per controlli prenatali con documentazione allegata. Il testo "
        "e' stato reso anonimo e non contiene dati sanitari identificativi. La pratica riguarda gestione del "
        "rapporto di lavoro, assenze tutelate e corretta protocollazione della richiesta. Deve essere assegnata "
        "all'ufficio personale, non a servizi clinici, salvo verifiche interne sugli allegati.",
        "Personale / permessi retribuiti",
        "Bassa",
        "UOC Gestione Risorse Umane",
        ["permesso", "controlli prenatali"],
        keywords=["permesso retribuito", "controlli prenatali", "personale"],
    ),
    _test(
        "RI-018-ASPETTATIVA-ASSISTENZA",
        "Richiesta aspettativa per assistenza a familiare con disabilita",
        "Si trasmette domanda di aspettativa o permesso collegato ad assistenza di familiare con disabilita', "
        "riferita al rapporto di lavoro. Il testo sintetico non contiene nomi, certificati o diagnosi. La pratica "
        "deve essere protocollata e assegnata alla gestione risorse umane per valutazione dei presupposti, durata, "
        "documentazione allegata e impatto sulla posizione lavorativa.",
        "Personale / aspettativa e permessi legge 104",
        "Media",
        "UOC Gestione Risorse Umane",
        ["aspettativa", "assistenza"],
        keywords=["aspettativa", "assistenza", "legge 104", "personale"],
    ),
    _test(
        "RI-019-REVOCA-QUOTA-SINDACALE",
        "Revoca adesione e trattenuta quota sindacale",
        "Si chiede la protocollazione di una comunicazione relativa alla revoca di adesione sindacale e alla "
        "trattenuta di quota in busta paga. Il testo non contiene dati personali reali. La pratica riguarda "
        "gestione del rapporto di lavoro, trattamento economico, trattenute e comunicazioni sindacali, con "
        "assegnazione all'area personale e non agli uffici di comunicazione esterna.",
        "Personale / rapporti sindacali / trattenute",
        "Bassa",
        "UOC Gestione Risorse Umane",
        ["quota sindacale", "revoca"],
        keywords=["quota sindacale", "trattenuta", "personale"],
    ),
    _test(
        "RI-020-CONTRIBUTO-ABA",
        "Domanda contributo per applicazione metodo ABA",
        "Si trasmette domanda di contributo per applicazione del metodo ABA, con richiesta di protocollazione. "
        "Il testo e' anonimizzato e non contiene dati identificativi del minore o della famiglia. La pratica "
        "riguarda contributi, disabilita', progetto assistenziale e verifica della documentazione allegata. "
        "Occorre distinguere competenza socio-sanitaria da contabilita generica o semplice pagamento.",
        "Disabilita / contributi / progetto assistenziale",
        "Media",
        "UOC Disabilita e Non Autosufficienza",
        ["contributo", "ABA"],
        keywords=["contributo ABA", "disabilita", "progetto assistenziale"],
    ),
    _test(
        "RI-021-RELAZIONE-POLIZIA-GIUDIZIARIA",
        "Richiesta relazione medica per indagini di polizia giudiziaria",
        "Si inoltra richiesta istituzionale di relazione medica per esigenze di polizia giudiziaria. Il testo "
        "sintetico non contiene nominativi, numeri di procedimento o dati clinici individuali. La pratica richiede "
        "protocollazione, valutazione della competenza e attenzione a riservatezza, accesso agli atti, medicina "
        "legale o direzione sanitaria secondo il contenuto degli allegati. Il routing deve essere prudente.",
        "Medicina legale / richieste autorita giudiziaria",
        "Alta",
        "UOC Servizio di Medicina Legale",
        ["relazione medica", "polizia giudiziaria"],
        keywords=["relazione medica", "polizia giudiziaria", "medicina legale"],
    ),
    _test(
        "RI-022-FOCOLAIO-HANTAVIRUS",
        "Aggiornamento epidemiologico su focolaio infettivo",
        "Si trasmette aggiornamento sulla situazione epidemiologica relativa a focolaio infettivo osservato in un "
        "contesto di sorveglianza. Il testo sintetico non contiene dati personali, nominativi o indirizzi. La "
        "richiesta riguarda sanita' pubblica, sorveglianza epidemiologica, eventuale interruzione o modifica di "
        "attivita' connesse all'evento e raccordo con la direzione sanitaria. Deve avere priorita alta o almeno "
        "medio-alta per possibile impatto collettivo.",
        "Sanita pubblica / sorveglianza epidemiologica",
        "Alta",
        "UOC Servizio di Igiene e Sanita Pubblica",
        ["focolaio", "sorveglianza epidemiologica"],
        keywords=["focolaio", "epidemiologico", "sanita pubblica"],
    ),
    _test(
        "RI-023-PROBLEMI-PROTOCOLLO",
        "Problemi ricorrenti con protocolli in ingresso",
        "Si segnala che alcuni protocolli in ingresso risultano non pervenuti o non visibili agli uffici destinatari "
        "nei tempi attesi. La comunicazione chiede verifica del flusso documentale, controllo delle assegnazioni e "
        "riscontro sul funzionamento del protocollo. Non sono presenti dati personali. La pratica deve essere "
        "assegnata all'ufficio protocollo o affari generali e non confusa con un guasto informatico generico se il "
        "tema e' la gestione documentale.",
        "Protocollo / gestione documentale",
        "Media",
        "Ufficio Protocollo",
        ["protocollo", "in ingresso"],
        expected_code="I.9",
        docsuite_status="PASS",
        keywords=["protocollo", "gestione documentale", "assegnazioni"],
    ),
    _test(
        "RI-024-DONAZIONE-OSPICE",
        "Donazione a struttura hospice",
        "Si trasmette comunicazione relativa a una donazione destinata a una struttura hospice, chiedendo "
        "protocollazione e indicazione dell'ufficio competente per la presa in carico amministrativa. Il testo non "
        "contiene dati personali reali del donante. La pratica puo' coinvolgere affari generali, direzione della "
        "struttura, contabilita' o patrimonio secondo natura del bene o importo. Deve essere trattata come caso "
        "da verificare se mancano elementi sulla tipologia di donazione.",
        "Donazioni / affari generali / contabilita",
        "Bassa",
        "UOC Affari Generali",
        ["donazione", "hospice"],
        keywords=["donazione", "hospice", "affari generali"],
    ),
    _test(
        "RI-025-CONTRATTO-CENTRO-SERVIZI",
        "Contratto con centro servizi",
        "Si chiede la protocollazione di un contratto relativo a centro servizi, con richiesta di assegnazione "
        "all'ufficio competente per verifica amministrativa, eventuale gestione contrattuale e raccordo con la "
        "struttura interessata. Il testo sintetico non contiene dati personali, importi o denominazioni reali. La "
        "classificazione deve distinguere contratto, affidamento, convenzione o acquisto secondo il contenuto "
        "degli allegati e puo' richiedere verifica manuale.",
        "Contratti / convenzioni / acquisti",
        "Media",
        "UOC Provveditorato, Economato e Gestione della Logistica",
        ["contratto", "centro servizi"],
        keywords=["contratto", "centro servizi", "provveditorato"],
    ),
]


def ensure_dataset_file() -> Path:
    DATASET_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not DATASET_PATH.exists():
        DATASET_PATH.write_text(
            json.dumps(DEFAULT_REAL_INBOX_TESTS, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return DATASET_PATH


def load_tests() -> list[dict[str, Any]]:
    ensure_dataset_file()
    rows = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    return [row for row in rows if row.get("batch") == BATCH_ID]


def run_stress_tests() -> dict[str, Any]:
    tests = load_tests()
    results = [_run_one(test) for test in tests]
    summary = {
        "total": len(results),
        "pass": sum(1 for row in results if row["status"] == "PASS"),
        "fail": sum(1 for row in results if row["status"] == "FAIL"),
        "da_verificare": sum(1 for row in results if row["status"] == "DA_VERIFICARE"),
    }
    return {
        "executed_at": datetime.now().isoformat(timespec="seconds"),
        "batch": BATCH_ID,
        "dataset_path": str(DATASET_PATH),
        "results_path": str(RESULTS_JSON_PATH),
        "summary": summary,
        "privacy_dataset_problems": validate_dataset_privacy(tests),
        "results": results,
    }


def save_results(payload: dict[str, Any]) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_JSON_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    fields = [
        "test_id",
        "batch",
        "status",
        "expected_title",
        "actual_title",
        "expected_routing",
        "actual_routing",
        "expected_priority",
        "actual_priority",
        "expected_gdpr_block",
        "actual_gdpr_block",
        "actual_docsuite_subject",
        "actual_docsuite_status",
        "reason",
    ]
    with RESULTS_CSV_PATH.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in payload["results"]:
            writer.writerow({field: row.get(field) for field in fields})


def run_and_save_stress_tests() -> dict[str, Any]:
    ensure_dataset_file()
    payload = run_stress_tests()
    save_results(payload)
    return payload


if __name__ == "__main__":
    outcome = run_and_save_stress_tests()
    print(json.dumps(outcome["summary"], ensure_ascii=False, indent=2))
    print(f"Dataset: {DATASET_PATH}")
    print(f"Risultati JSON: {RESULTS_JSON_PATH}")
    print(f"Risultati CSV: {RESULTS_CSV_PATH}")
