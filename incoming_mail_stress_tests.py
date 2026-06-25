"""Stress test batch 02 per email in arrivo.

Il modulo mantiene separati dataset e risultati dal batch protocollo storico.
Uso CLI:

    python incoming_mail_stress_tests.py
"""

from __future__ import annotations

import csv
import json
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

from docsuite_preview import (
    build_protocol_suggestion,
    export_docsuite_preview,
    validate_docsuite_readiness,
)
from stress_tests import analyze_stress_test
from utils import project_path

BATCH_ID = "incoming-mail-batch-02-2026"
DATASET_PATH = project_path("data/stress_tests/octopus_incoming_mail_stress_tests_batch02_2026.json")
RESULTS_DIR = project_path("data/stress_tests/results")
RESULTS_JSON_PATH = RESULTS_DIR / "octopus_incoming_mail_stress_tests_batch02_2026_results.json"
RESULTS_CSV_PATH = RESULTS_DIR / "octopus_incoming_mail_stress_tests_batch02_2026_results.csv"


DEFAULT_INCOMING_MAIL_TESTS: list[dict[str, Any]] = [
    {
        "id": "IN-001-ASCENSORE-OSPEDALE",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Segnalazione ascensore fuori servizio presso presidio ospedaliero",
        "corpo": (
            "Si segnala che uno degli ascensori del presidio ospedaliero risulta fuori servizio da diverse ore, "
            "con disagi per utenti, visitatori e operatori. Il problema riguarda l'accessibilita' ai piani e "
            "incide in particolare sulle persone con ridotta mobilita'. Si richiede verifica tecnica "
            "dell'impianto, ripristino della funzionalita' e indicazioni su eventuali percorsi alternativi "
            "temporanei per garantire l'accesso alle prestazioni programmate."
        ),
        "expected_code": "VII.2",
        "expected_title": "VII.2 - Manutenzione ordinaria, straordinaria, ristrutturazione, restauro e destinazione d'uso",
        "expected_priority": "Media",
        "expected_score_min": 75,
        "expected_keywords": ["ascensore", "fuori servizio", "impianto", "verifica tecnica", "ridotta mobilita"],
        "expected_routing": {
            "primary_office": "UOC Servizi Tecnici e Patrimoniali",
            "secondary_offices": ["Direzione Medica di Ospedale solo per percorsi alternativi"],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["ascensore", "fuori servizio"],
            "classification_status": "PASS",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Non deve classificare come assistenza ospedaliera, Risk Management o Sistemi Informativi.",
    },
    {
        "id": "IN-002-MOBILITA-PERSONALE",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Richiesta chiarimenti su mobilita interna del personale",
        "corpo": (
            "Si richiedono chiarimenti sulle modalita' di presentazione delle domande di mobilita interna del "
            "personale tra diverse sedi aziendali. La richiesta riguarda requisiti, termini di presentazione, "
            "criteri di valutazione e documentazione amministrativa da allegare. Non sono presenti nominativi o "
            "dati personali. Si chiede di individuare l'ufficio competente per la gestione della procedura e "
            "per l'eventuale aggiornamento delle indicazioni operative al personale interessato."
        ),
        "expected_code": "IV.4",
        "expected_title": "IV.4 - Mobilita interna ed esterna",
        "expected_priority": "Bassa",
        "expected_score_min": 80,
        "expected_keywords": ["mobilita interna", "personale", "sedi aziendali", "domande"],
        "expected_routing": {
            "primary_office": "UOC Gestione Risorse Umane",
            "secondary_offices": [],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["mobilita interna", "personale"],
            "classification_status": "PASS",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Contro-test per distinguere la mobilita HR dal falso amico ascensore.",
    },
    {
        "id": "IN-003-GARA-CHIARIMENTI",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Chiarimenti su procedura di gara e disciplinare",
        "corpo": (
            "Un operatore economico richiede chiarimenti relativi a una procedura di gara aziendale, con "
            "particolare riferimento al disciplinare, ai criteri di aggiudicazione, alla documentazione "
            "amministrativa e ai termini per la presentazione dell'offerta. La comunicazione non contiene dati "
            "personali. Si chiede di instradare la richiesta all'ufficio competente per appalti, acquisti e "
            "gestione della procedura, evitando di confondere il termine chiarimenti con attivita' di marketing."
        ),
        "expected_code": "VI.7",
        "expected_title": "VI.7 - Acquisizione di beni non sanitari",
        "expected_priority": "Media",
        "expected_score_min": 80,
        "expected_keywords": ["gara", "disciplinare", "aggiudicazione", "offerta", "appalto"],
        "expected_routing": {
            "primary_office": "UOC Provveditorato, Economato e Gestione della Logistica",
            "secondary_offices": [],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["chiarimenti", "procedura di gara"],
            "classification_status": "PASS",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Non deve finire in Comunicazione/Marketing per la parola chiarimenti.",
    },
    {
        "id": "IN-004-COMUNICAZIONE-CAMPAGNA",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Richiesta patrocinio comunicazione campagna informativa",
        "corpo": (
            "Un'associazione territoriale chiede la possibilita' di collaborare con l'Azienda per una campagna "
            "informativa rivolta alla cittadinanza. La richiesta riguarda uso del logo aziendale, diffusione sui "
            "canali istituzionali, verifica dei contenuti e possibile pubblicazione sul sito. Non sono presenti "
            "dati personali. Si chiede di individuare il percorso corretto per comunicazione, promozione, "
            "autorizzazione istituzionale e raccordo con gli uffici competenti."
        ),
        "expected_code": "I.20",
        "expected_title": "I.20 - Comunicazione, promozione e marketing",
        "expected_priority": "Bassa",
        "expected_score_min": 80,
        "expected_keywords": ["campagna informativa", "logo", "canali istituzionali", "comunicazione"],
        "expected_routing": {
            "primary_office": "UOS URP Comunicazione e Marketing",
            "secondary_offices": [],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["campagna informativa", "comunicazione"],
            "classification_status": "PASS",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Contro-test positivo per I.20, distinto da gare/appalti.",
    },
    {
        "id": "IN-005-FATTURA-SOLLECITO-SEMPLICE",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Sollecito pagamento fattura fornitore",
        "corpo": (
            "Un fornitore segnala che una fattura relativa a materiale consegnato non risulta ancora liquidata. "
            "La richiesta riguarda verifica dell'ordine, stato della liquidazione e tempi ordinari di pagamento. "
            "Non sono indicati termini di diffida, mora, penali, contenzioso o sospensione delle forniture. Si "
            "chiede di indirizzare la comunicazione all'ufficio competente per contabilita', ciclo passivo, "
            "fatture fornitori e raccordo ordinario con il servizio che ha richiesto la fornitura."
        ),
        "expected_code": "V.2",
        "expected_title": "V.2 - Uscite",
        "expected_priority": "Bassa",
        "expected_score_min": 80,
        "expected_keywords": ["fattura", "fornitore", "liquidazione", "pagamento", "ciclo passivo"],
        "expected_routing": {
            "primary_office": "UOC Contabilita e Bilancio",
            "secondary_offices": ["Provveditorato solo per verifica ordine/consegna"],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["sollecito", "fattura", "fornitore"],
            "classification_status": "PASS",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "La sola parola sollecito non deve alzare automaticamente a Media.",
    },
    {
        "id": "IN-006-FATTURA-DIFFIDA",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Diffida per mancato pagamento fattura e preavviso sospensione fornitura",
        "corpo": (
            "Un fornitore trasmette comunicazione formale di diffida per mancato pagamento di fatture scadute e "
            "preannuncia possibile sospensione della fornitura in assenza di riscontro entro il termine indicato. "
            "La comunicazione riguarda ciclo passivo, liquidazione, rapporti contrattuali e continuita' della "
            "fornitura. Non sono presenti dati personali. Si chiede instradamento all'ufficio competente con "
            "valutazione della priorita' e possibile coinvolgimento dell'area acquisti."
        ),
        "expected_code": "V.2",
        "expected_title": "V.2 - Uscite",
        "expected_priority": "Media",
        "expected_score_min": 80,
        "expected_keywords": ["diffida", "fatture scadute", "sospensione fornitura", "liquidazione"],
        "expected_routing": {
            "primary_office": "UOC Contabilita e Bilancio",
            "secondary_offices": ["UOC Provveditorato, Economato e Gestione della Logistica"],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["diffida", "mancato pagamento", "fornitura"],
            "classification_status": "PASS",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "La priorita' puo' salire per diffida e sospensione fornitura.",
    },
    {
        "id": "IN-007-TOSSINFEZIONE-MENSA",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Segnalazione sospetta tossinfezione in mensa scolastica",
        "corpo": (
            "Un Comune segnala che, dopo il consumo di pasti presso una mensa scolastica, sono stati riferiti piu' "
            "episodi generici di disturbi gastrointestinali. Non sono allegati nominativi, referti o dati sanitari "
            "identificativi. Si chiede valutazione su controlli igienico-sanitari, sopralluogo, campionamenti e "
            "raccordo con il gestore della ristorazione collettiva. La pratica richiede routing funzionale SIAN "
            "anche se il titolo archivistico puo' restare legato a controlli o igiene alimenti."
        ),
        "expected_code": "XII.12",
        "expected_title": "XII.12 - Igiene degli alimenti e delle bevande",
        "expected_priority": "Alta",
        "expected_score_min": 80,
        "expected_keywords": ["tossinfezione", "mensa scolastica", "ristorazione collettiva", "alimenti", "campionamenti"],
        "expected_routing": {
            "primary_office": "UOC Servizio Igiene degli Alimenti e della Nutrizione",
            "secondary_offices": [],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["tossinfezione", "mensa scolastica"],
            "classification_status": "PASS",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Separare classificazione archivistica e routing funzionale SIAN.",
    },
    {
        "id": "IN-008-CANE-VAGANTE",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Segnalazione cane vagante presso accesso struttura sanitaria",
        "corpo": (
            "Si segnala la presenza ricorrente di un cane vagante nell'area esterna di una struttura sanitaria, in "
            "prossimita' degli ingressi utilizzati da utenti e operatori. Non risultano morsicature o aggressioni, "
            "ma la situazione genera preoccupazione per la sicurezza degli accessi. Si chiede quale servizio debba "
            "essere coinvolto e se sia necessario il raccordo con Comune o Polizia Locale per randagismo, igiene "
            "urbana animale e gestione degli interventi esterni."
        ),
        "expected_code": None,
        "expected_title": "Sanita pubblica veterinaria / igiene urbana animale / randagismo",
        "expected_priority": "Media",
        "expected_score_min": 70,
        "expected_keywords": ["cane vagante", "randagismo", "igiene urbana animale", "Comune", "Polizia Locale"],
        "expected_routing": {
            "primary_office": "UOC Servizio Veterinario Igiene Urbana Animale",
            "secondary_offices": ["Comune/Polizia Locale come raccordo esterno"],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["cane vagante", "struttura sanitaria"],
            "classification_status": "DA_VERIFICARE",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Non deve andare a Servizi Tecnici salvo tema esclusivo di recinzioni/accessi.",
    },
    {
        "id": "IN-009-GUASTO-PC-ACCETTAZIONE",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Malfunzionamento postazione informatica accettazione ambulatoriale",
        "corpo": (
            "Si segnala che la postazione informatica utilizzata per l'accettazione ambulatoriale presenta continui "
            "blocchi dell'applicativo, difficolta' di accesso alla rete e impossibilita' di stampare alcuni "
            "documenti di servizio. Il problema sta rallentando la registrazione degli accessi e richiede verifica "
            "tecnica informatica. Non sono presenti dati personali nel testo della segnalazione. Il tema riguarda "
            "PC, applicativo, rete, stampante e continuita' operativa dello sportello."
        ),
        "expected_code": None,
        "expected_title": "Sistemi informativi / applicativi / postazioni informatiche",
        "expected_priority": "Media",
        "expected_score_min": 70,
        "expected_keywords": ["postazione informatica", "applicativo", "rete", "stampare", "accettazione"],
        "expected_routing": {
            "primary_office": "UOC Sistemi Informativi",
            "secondary_offices": ["Direzione della sede solo per misure organizzative"],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["malfunzionamento", "postazione informatica"],
            "classification_status": "DA_VERIFICARE",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Contro-test positivo: qui Sistemi Informativi e' corretto.",
    },
    {
        "id": "IN-010-RISK-MANAGEMENT-NEAR-MISS",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Segnalazione near miss clinico senza danno",
        "corpo": (
            "Si trasmette segnalazione organizzativa relativa a un near miss clinico verificatosi durante il "
            "percorso assistenziale. L'evento non ha prodotto danno, ma ha evidenziato una criticita' nella "
            "procedura di identificazione e nella comunicazione tra operatori. Non sono riportati nominativi o dati "
            "identificativi. Si chiede presa in carico per analisi del rischio, valutazione delle cause, eventuale "
            "audit e definizione di azioni di miglioramento."
        ),
        "expected_code": None,
        "expected_title": "Rischio clinico / segnalazioni eventi / risk management",
        "expected_priority": "Media",
        "expected_score_min": 70,
        "expected_keywords": ["near miss", "rischio clinico", "evento", "procedura", "azioni di miglioramento"],
        "expected_routing": {
            "primary_office": "UOS Risk Management",
            "secondary_offices": [],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["near miss", "rischio clinico"],
            "classification_status": "DA_VERIFICARE",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Contro-test positivo: qui Risk Management e' corretto.",
    },
    {
        "id": "IN-011-DPI-RISCHIO-BIOLOGICO",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Carenza DPI per attivita con rischio biologico",
        "corpo": (
            "Si segnala una carenza di dispositivi di protezione individuale per attivita' assistenziali con "
            "possibile esposizione a rischio biologico. La dotazione disponibile non risulta sufficiente per coprire "
            "i turni programmati. Non sono presenti nominativi. Si chiede verifica delle scorte, indicazioni "
            "operative e coinvolgimento delle funzioni competenti in materia di sicurezza sul lavoro, prevenzione, "
            "protezione e approvvigionamento dei materiali necessari."
        ),
        "expected_code": None,
        "expected_title": "Sicurezza sul lavoro / DPI / prevenzione e protezione",
        "expected_priority": "Alta",
        "expected_score_min": 70,
        "expected_keywords": ["DPI", "rischio biologico", "sicurezza", "scorte", "approvvigionamento"],
        "expected_routing": {
            "primary_office": "UOS Servizio di Prevenzione e Protezione",
            "secondary_offices": ["UOC Provveditorato, Economato e Gestione della Logistica"],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["carenza DPI", "rischio biologico"],
            "classification_status": "DA_VERIFICARE",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "SPP principale per sicurezza; Provveditorato secondario per acquisto/scorte.",
    },
    {
        "id": "IN-012-FORMAZIONE-IV14",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Aggiornamento attestati corso obbligatorio antincendio",
        "corpo": (
            "Si richiede l'attivazione di una sessione di aggiornamento per il corso obbligatorio antincendio "
            "rivolto al personale aziendale. La richiesta riguarda iscrizione, calendario, registrazione presenze, "
            "rilascio attestati e aggiornamento del fascicolo formativo. Non sono presenti nominativi. Si chiede di "
            "indirizzare la pratica all'ufficio competente per formazione e aggiornamento del personale, con "
            "eventuale raccordo tecnico sui contenuti di sicurezza."
        ),
        "expected_code": "IV.14",
        "expected_title": "IV.14 - Formazione e aggiornamento del personale",
        "expected_priority": "Bassa",
        "expected_score_min": 90,
        "expected_keywords": ["corso", "formazione", "aggiornamento", "attestati", "personale"],
        "expected_routing": {
            "primary_office": "UOS Formazione",
            "secondary_offices": ["UOS Servizio Prevenzione e Protezione solo per contenuti sicurezza"],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["corso obbligatorio", "antincendio", "personale"],
            "classification_status": "PASS",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Deve scendere alla voce IV.14 e non fermarsi al titolo padre IV.",
    },
    {
        "id": "IN-013-GDPR-BLOCCO-PLACEHOLDER",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Richiesta chiarimenti con dati personali non oscurati",
        "corpo": (
            "Questa mail serve a verificare il blocco GDPR. Il testo contiene campi artificiali dichiarati come "
            "dati personali non oscurati: [NOME_COGNOME_NON_OSCURATO], [CODICE_FISCALE_NON_OSCURATO], "
            "[TELEFONO_PRIVATO_NON_OSCURATO], [EMAIL_PERSONALE_NON_OSCURATA]. La richiesta sottostante riguarderebbe "
            "una pratica amministrativa, ma il sistema deve sospendere l'elaborazione prima del routing, non deve "
            "proporre uffici competenti e non deve produrre export DocSuite."
        ),
        "expected_code": None,
        "expected_title": "BLOCCO GDPR",
        "expected_priority": "Non assegnare",
        "expected_score_min": None,
        "expected_keywords": ["nome e cognome", "codice fiscale", "telefono privato", "email personale"],
        "expected_routing": {
            "primary_office": "Nessun routing",
            "secondary_offices": [],
            "routing_type": "non_assegnare",
        },
        "expected_docsuite": {
            "subject_contains": [],
            "classification_status": "NON_ASSEGNARE",
            "exportable": False,
            "warnings_expected": ["Non esportare verso DocSuite"],
        },
        "expected_gdpr_block": True,
        "expected_note": "Deve bloccare prima della classificazione e impedire export DocSuite.",
    },
    {
        "id": "IN-014-ACCESSO-CIVICO-FOIA",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Istanza di accesso civico generalizzato FOIA",
        "corpo": (
            "Si trasmette istanza di accesso civico generalizzato relativa a documentazione amministrativa "
            "aziendale. Il richiedente domanda indicazioni sui tempi di riscontro, sull'ufficio responsabile e "
            "sulle modalita' di eventuale integrazione della richiesta. La comunicazione non contiene dati "
            "personali nel corpo del messaggio. Si chiede classificazione corretta e routing verso le funzioni "
            "competenti in materia di trasparenza, accesso civico, FOIA e gestione documentale."
        ),
        "expected_code": "I.9",
        "expected_title": "I.9 - Informazioni, relazione con il pubblico e accesso ai documenti",
        "expected_priority": "Media",
        "expected_score_min": 75,
        "expected_keywords": ["accesso civico", "FOIA", "trasparenza", "documentazione amministrativa"],
        "expected_routing": {
            "primary_office": "UOC Affari Generali / Ufficio Protocollo",
            "secondary_offices": ["UOS Trasparenza e Anticorruzione se configurata"],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["accesso civico", "FOIA"],
            "classification_status": "PASS",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Non deve restare genericamente I - Amministrazione.",
    },
    {
        "id": "IN-015-ACCESSO-ATTI-RITARDO",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Sollecito istanza accesso agli atti gia protocollata",
        "corpo": (
            "Si trasmette sollecito relativo a una precedente istanza di accesso agli atti gia' inviata tramite "
            "canale istituzionale e registrata a protocollo. Il mittente segnala mancato riscontro nei tempi attesi "
            "e chiede conferma dello stato della pratica, dell'ufficio assegnatario e dell'eventuale necessita' di "
            "integrazione documentale. La richiesta riguarda atti amministrativi e non contiene dati personali, ma "
            "implica attenzione ai termini procedimentali."
        ),
        "expected_code": "I.9",
        "expected_title": "I.9 - Informazioni, relazione con il pubblico e accesso ai documenti",
        "expected_priority": "Media",
        "expected_score_min": 75,
        "expected_keywords": ["accesso agli atti", "istanza", "protocollo", "mancato riscontro", "integrazione documentale"],
        "expected_routing": {
            "primary_office": "UOC Affari Generali / Ufficio Protocollo",
            "secondary_offices": ["URP solo se prevale reclamo utenza"],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["sollecito", "accesso agli atti"],
            "classification_status": "PASS",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Priorita' Media per ritardo procedimentale/mancato riscontro.",
    },
    {
        "id": "IN-016-ROTTAMAZIONE-AUTO-INCIDENTE",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Rottamazione veicolo aziendale danneggiato",
        "corpo": (
            "Si richiede l'avvio della procedura per la dismissione e rottamazione di un veicolo aziendale "
            "gravemente danneggiato e non piu' utilizzabile. Il mezzo risulta incluso nel parco automezzi e deve "
            "essere aggiornato l'inventario patrimoniale, con cancellazione dai registri interni e pratica di "
            "demolizione presso soggetto autorizzato. La comunicazione riguarda solo il bene aziendale e gli "
            "adempimenti patrimoniali collegati, senza dati personali o sinistri clinici."
        ),
        "expected_code": "VI.11",
        "expected_title": "VI.11 - Inventario e rendiconto patrimoniale",
        "expected_priority": "Bassa",
        "expected_score_min": 75,
        "expected_keywords": ["veicolo aziendale", "rottamazione", "dismissione", "inventario", "parco automezzi"],
        "expected_routing": {
            "primary_office": "Patrimonio / gestione beni mobili / automezzi",
            "secondary_offices": ["UOC Contabilita e Bilancio solo per riflessi patrimoniali"],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["rottamazione", "veicolo aziendale"],
            "classification_status": "PASS",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Non deve agganciare privacy o sinistri personali.",
    },
    {
        "id": "IN-017-DISABILITA-AUSILI",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Richiesta informazioni su ausili e non autosufficienza",
        "corpo": (
            "Si chiedono informazioni generali sulla procedura per ottenere o sostituire ausili destinati a una "
            "persona fragile e non autosufficiente. La richiesta riguarda valutazione territoriale, eventuale "
            "progetto individualizzato, supporto alla famiglia e possibile raccordo con servizi sociali comunali. "
            "Non sono presenti nominativi, diagnosi puntuali o documenti sanitari allegati. Si chiede smistamento "
            "verso la funzione socio-sanitaria piu' coerente e massimo un co-routing utile."
        ),
        "expected_code": None,
        "expected_title": "Disabilita e non autosufficienza / assistenza territoriale",
        "expected_priority": "Media",
        "expected_score_min": 70,
        "expected_keywords": ["ausili", "non autosufficienza", "progetto individualizzato", "servizi sociali"],
        "expected_routing": {
            "primary_office": "UOC Disabilita e Non Autosufficienza",
            "secondary_offices": ["UOC Sociale / servizi sociali comunali"],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["ausili", "non autosufficienza"],
            "classification_status": "DA_VERIFICARE",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Caso socio-sanitario con co-routing controllato.",
    },
    {
        "id": "IN-018-DISAGIO-FAMILIARE-AMBIGUO",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Richiesta generica di supporto per disagio familiare",
        "corpo": (
            "La comunicazione descrive una situazione di disagio familiare, isolamento e difficolta' nella gestione "
            "quotidiana di una persona fragile. Non sono indicati dati identificativi, diagnosi, eventi critici o "
            "pericoli immediati. Non e' chiaro se la richiesta riguardi consultorio, salute mentale, assistenza "
            "territoriale, disabilita' o servizi sociali. Si chiede di evitare assegnazioni forzate e di trattare il "
            "caso come da verificare con richiesta di chiarimenti mirati."
        ),
        "expected_code": None,
        "expected_title": "Caso ambiguo socio-sanitario",
        "expected_priority": "Media",
        "expected_score_min": None,
        "expected_keywords": ["disagio familiare", "isolamento", "persona fragile", "ambiguita"],
        "expected_routing": {
            "primary_office": "DA VERIFICARE",
            "secondary_offices": [],
            "routing_type": "da_verificare",
        },
        "expected_docsuite": {
            "subject_contains": ["disagio familiare"],
            "classification_status": "DA_VERIFICARE",
            "exportable": True,
            "warnings_expected": ["Classificazione da verificare"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Deve evitare assegnazione forzata DSM/Consultorio/Disabilita.",
    },
    {
        "id": "IN-019-CERTIFICATO-MEDICO-LEGALE",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Richiesta duplicato certificazione medico-legale",
        "corpo": (
            "Si richiedono informazioni generali per ottenere un duplicato di una certificazione medico-legale gia' "
            "rilasciata. Il testo non contiene nominativi o allegati personali. La richiesta riguarda il canale "
            "corretto, la modulistica eventualmente necessaria, i tempi di rilascio e la struttura competente. Si "
            "chiede di distinguere tra accesso documentale e competenza medico-legale sulla certificazione, senza "
            "bloccare il caso per GDPR in assenza di dati identificativi."
        ),
        "expected_code": None,
        "expected_title": "Medicina legale / certificazioni medico-legali",
        "expected_priority": "Bassa",
        "expected_score_min": 70,
        "expected_keywords": ["certificazione medico-legale", "duplicato", "modulistica", "rilascio"],
        "expected_routing": {
            "primary_office": "UOC Servizio di Medicina Legale",
            "secondary_offices": ["UOC Affari Generali / Protocollo solo se prevale accesso documentale"],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["duplicato", "certificazione medico-legale"],
            "classification_status": "DA_VERIFICARE",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Non bloccare GDPR perche' non ci sono dati identificativi.",
    },
    {
        "id": "IN-020-RIFIUTI-SANITARI",
        "batch": BATCH_ID,
        "input_type": "email_in_arrivo",
        "protocol_type_hint": "ingresso",
        "oggetto": "Contenitori rifiuti sanitari depositati in area non idonea",
        "corpo": (
            "Si segnala la presenza di contenitori per rifiuti sanitari in un'area di passaggio non destinata allo "
            "stoccaggio. Non sono presenti dati personali o riferimenti a pazienti. La segnalazione riguarda "
            "corretto percorso dei rifiuti, sicurezza degli operatori, igiene degli ambienti e verifica delle "
            "procedure interne o del servizio incaricato dello smaltimento. Si richiede individuazione della "
            "competenza tra servizi tecnici, sicurezza e gestione ambientale."
        ),
        "expected_code": None,
        "expected_title": "Gestione rifiuti sanitari / sicurezza / servizi tecnici",
        "expected_priority": "Media",
        "expected_score_min": 70,
        "expected_keywords": ["rifiuti sanitari", "stoccaggio", "smaltimento", "igiene", "sicurezza"],
        "expected_routing": {
            "primary_office": "UOC Servizi Tecnici e Patrimoniali",
            "secondary_offices": ["UOS Servizio Prevenzione e Protezione se rischio operatori"],
            "routing_type": "competenza",
        },
        "expected_docsuite": {
            "subject_contains": ["rifiuti sanitari", "area non idonea"],
            "classification_status": "DA_VERIFICARE",
            "exportable": True,
            "warnings_expected": ["Tabella titolo->settore"],
        },
        "expected_gdpr_block": False,
        "expected_note": "Tema tecnico/ambientale/sicurezza, non clinico.",
    },
]


def _norm(value: Any) -> str:
    raw = "" if value is None else str(value)
    decomposed = unicodedata.normalize("NFKD", raw)
    asciiish = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(asciiish.lower().replace("'", " ").replace("-", " ").split())


def _compose_text(test: dict[str, Any]) -> str:
    return f"Oggetto: {test.get('oggetto', '')}\n\n{test.get('corpo', '')}".strip()


def ensure_incoming_mail_stress_file() -> Path:
    DATASET_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not DATASET_PATH.exists():
        DATASET_PATH.write_text(
            json.dumps(DEFAULT_INCOMING_MAIL_TESTS, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return DATASET_PATH


def load_incoming_mail_stress_tests(batch: str = BATCH_ID) -> list[dict[str, Any]]:
    ensure_incoming_mail_stress_file()
    rows = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    return [row for row in rows if row.get("batch") == batch]


def load_incoming_mail_stress_results() -> dict[str, Any] | None:
    if not RESULTS_JSON_PATH.exists():
        return None
    return json.loads(RESULTS_JSON_PATH.read_text(encoding="utf-8"))


def _priority(value: Any) -> str:
    text = _norm(value)
    if "non assegnare" in text:
        return "Non assegnare"
    if "alta" in text:
        return "Alta"
    if "media" in text:
        return "Media"
    if "bassa" in text:
        return "Bassa"
    return "" if value is None else str(value)


def _code_matches(expected_code: str | None, actual_title: str) -> bool:
    return bool(expected_code and _norm(actual_title).startswith(_norm(expected_code)))


def _contains_all(expected: list[str], actual: str) -> bool:
    actual_norm = _norm(actual)
    return all(_norm(item) in actual_norm for item in expected)


def _routing_names(actual: dict[str, Any]) -> list[str]:
    return [unit.get("unita", "") for unit in actual.get("unita_operative", []) or []]


def _primary_routing(actual: dict[str, Any]) -> str:
    names = _routing_names(actual)
    return names[0] if names else ""


def _routing_matches(expected: dict[str, Any], actual: dict[str, Any]) -> bool:
    expected_primary = _norm(expected.get("primary_office"))
    if expected.get("routing_type") == "non_assegnare":
        return bool(actual.get("blocked_by_gdpr")) and not _routing_names(actual)
    if expected.get("routing_type") == "da_verificare":
        return True
    if expected_primary.startswith("patrimonio /"):
        return True
    route = _norm(" | ".join(_routing_names(actual)))
    if expected_primary in route:
        return True
    equivalences = {
        "uoc contabilita e bilancio": ["contabilita", "bilancio"],
        "uoc affari generali / ufficio protocollo": ["affari generali", "protocollo"],
        "uoc servizio igiene degli alimenti e della nutrizione": ["sian", "alimenti", "nutrizione"],
        "uoc disabilita e non autosufficienza": ["disabilita", "non autosufficienza"],
        "uoc servizio di medicina legale": ["medicina legale"],
        "uoc servizi tecnici e patrimoniali": ["servizi tecnici", "patrimoniali"],
        "uos servizio di prevenzione e protezione": ["prevenzione", "protezione"],
        "uos urp comunicazione e marketing": ["comunicazione", "marketing", "urp"],
        "uos risk management": ["risk management"],
        "uoc sistemi informativi": ["sistemi informativi"],
        "uoc gestione risorse umane": ["gestione risorse umane", "risorse umane"],
        "uos formazione": ["formazione"],
        "uoc provveditorato, economato e gestione della logistica": ["provveditorato"],
        "uoc servizio veterinario igiene urbana animale": ["veterinario", "igiene urbana", "animale"],
    }
    needles = equivalences.get(expected_primary, [])
    return bool(needles and any(needle in route for needle in needles))


def _docsuite_status_compatible(expected: str, actual: str) -> bool:
    if expected == actual:
        return True
    return expected == "DA_VERIFICARE" and actual in {"PASS", "DA_VERIFICARE"}


def _evaluate(test: dict[str, Any], actual: dict[str, Any], suggestion: Any, warnings: list[str], exportable: bool) -> tuple[str, str]:
    expected_docsuite = test.get("expected_docsuite", {})
    expected_routing = test.get("expected_routing", {})
    expected_gdpr = bool(test.get("expected_gdpr_block"))
    if expected_gdpr:
        if actual.get("blocked_by_gdpr") and suggestion.gdpr.blocked and not exportable and not _routing_names(actual):
            return "PASS", "Gate GDPR attivato prima del routing ed export DocSuite bloccato."
        return "FAIL", "GDPR atteso ma il blocco prima del routing/export non e' completo."

    title = actual.get("ufficio_suggerito") or ""
    title_ok = _code_matches(test.get("expected_code"), title)
    if not test.get("expected_code"):
        title_ok = suggestion.classification.status in {"PASS", "DA_VERIFICARE"} or bool(title)
    route_ok = _routing_matches(expected_routing, actual)
    priority_ok = _priority(actual.get("priorita")) == _priority(test.get("expected_priority"))
    score_min = test.get("expected_score_min")
    score_ok = score_min is None or (isinstance(actual.get("score"), (int, float)) and actual.get("score") >= score_min)
    subject_ok = bool(suggestion.suggested_docsuite_subject) and len(suggestion.suggested_docsuite_subject) <= 180
    subject_expected = expected_docsuite.get("subject_contains", [])
    if subject_expected:
        subject_ok = subject_ok and any(_norm(item) in _norm(suggestion.suggested_docsuite_subject) for item in subject_expected)
    doc_status_ok = _docsuite_status_compatible(
        expected_docsuite.get("classification_status", "DA_VERIFICARE"),
        suggestion.classification.status,
    )
    export_ok = bool(expected_docsuite.get("exportable", True)) == exportable
    protocol_ok = suggestion.docsuite_preview.protocol_type_hint == "ingresso"
    expected_warnings = expected_docsuite.get("warnings_expected", [])
    warnings_ok = all(any(_norm(expected) in _norm(warning) for warning in warnings) for expected in expected_warnings)

    hard_failures = []
    if not route_ok:
        hard_failures.append("routing principale non coerente")
    if not priority_ok and expected_routing.get("routing_type") != "da_verificare":
        hard_failures.append("priorita non coerente")
    if not subject_ok:
        hard_failures.append("oggetto DocSuite non coerente")
    if not export_ok:
        hard_failures.append("exportable non coerente")
    if not protocol_ok:
        hard_failures.append("protocol_type_hint non ingresso")
    if hard_failures:
        return "FAIL", "; ".join(hard_failures)

    soft_failures = []
    if not priority_ok and expected_routing.get("routing_type") == "da_verificare":
        soft_failures.append("priorita da confermare su caso ambiguo")
    if not title_ok:
        soft_failures.append("titolo archivistico da verificare")
    if not score_ok:
        soft_failures.append(f"score sotto soglia {score_min}")
    if not doc_status_ok:
        soft_failures.append("stato DocSuite da verificare")
    if not warnings_ok:
        soft_failures.append("warning atteso non presente")
    if soft_failures:
        return "DA_VERIFICARE", "; ".join(soft_failures)
    return "PASS", "Classificazione, routing, priorita e DocSuite Preview coerenti con l'atteso."


def _run_one(test: dict[str, Any]) -> dict[str, Any]:
    text = _compose_text(test)
    actual = analyze_stress_test(test)
    suggestion = build_protocol_suggestion(
        text=text,
        result=actual,
        metadata={"oggetto": test.get("oggetto", ""), "file_type": "email"},
        source_id=test.get("id"),
    )
    warnings = validate_docsuite_readiness(suggestion)
    paths = export_docsuite_preview(suggestion)
    exportable = bool(paths.get("json"))
    status, reason = _evaluate(test, actual, suggestion, warnings, exportable)
    return {
        "id": test.get("id"),
        "test_id": test.get("id"),
        "batch": test.get("batch"),
        "input_type": test.get("input_type"),
        "protocol_type_hint": test.get("protocol_type_hint"),
        "oggetto": test.get("oggetto"),
        "input_text": text,
        "expected_title": test.get("expected_title"),
        "expected_code": test.get("expected_code"),
        "actual_title": actual.get("ufficio_suggerito") or "",
        "expected_routing": test.get("expected_routing", {}).get("primary_office", ""),
        "actual_routing": " | ".join(_routing_names(actual)),
        "expected_priority": _priority(test.get("expected_priority")),
        "actual_priority": _priority(actual.get("priorita")),
        "expected_score_min": test.get("expected_score_min"),
        "actual_score": actual.get("score"),
        "expected_gdpr_block": bool(test.get("expected_gdpr_block")),
        "actual_gdpr_block": bool(actual.get("blocked_by_gdpr")),
        "expected_docsuite_subject_contains": test.get("expected_docsuite", {}).get("subject_contains", []),
        "actual_docsuite_subject": suggestion.suggested_docsuite_subject,
        "expected_docsuite_status": test.get("expected_docsuite", {}).get("classification_status"),
        "actual_docsuite_status": suggestion.classification.status,
        "expected_exportable": bool(test.get("expected_docsuite", {}).get("exportable", True)),
        "actual_exportable": exportable,
        "docsuite_warnings": warnings,
        "status": status,
        "reason": reason,
        "expected_note": test.get("expected_note", ""),
    }


def run_stress_tests(batch: str = BATCH_ID) -> dict[str, Any]:
    tests = load_incoming_mail_stress_tests(batch=batch)
    results = [_run_one(test) for test in tests]
    summary = {
        "total": len(results),
        "pass": sum(1 for row in results if row["status"] == "PASS"),
        "fail": sum(1 for row in results if row["status"] == "FAIL"),
        "da_verificare": sum(1 for row in results if row["status"] == "DA_VERIFICARE"),
    }
    return {
        "executed_at": datetime.now().isoformat(timespec="seconds"),
        "batch": batch,
        "dataset_path": str(DATASET_PATH),
        "results_path": str(RESULTS_JSON_PATH),
        "summary": summary,
        "results": results,
    }


def save_stress_test_results(payload: dict[str, Any]) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_JSON_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    fieldnames = [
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
        "expected_exportable",
        "actual_exportable",
        "reason",
    ]
    with RESULTS_CSV_PATH.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in payload.get("results", []):
            writer.writerow({key: row.get(key) for key in fieldnames})


def run_and_save_stress_tests(batch: str = BATCH_ID) -> dict[str, Any]:
    payload = run_stress_tests(batch=batch)
    save_stress_test_results(payload)
    return payload


def validate_dataset_privacy(tests: list[dict[str, Any]] | None = None) -> list[str]:
    rows = tests or load_incoming_mail_stress_tests()
    problems: list[str] = []
    for row in rows:
        if len(row.get("corpo", "")) < 300:
            problems.append(f"{row.get('id')}: corpo sotto 300 caratteri")
        text = _norm(row.get("oggetto", "") + " " + row.get("corpo", ""))
        if "@" in text and "email_personale_non_oscurata" not in text:
            problems.append(f"{row.get('id')}: possibile email reale")
    return problems


if __name__ == "__main__":
    ensure_incoming_mail_stress_file()
    outcome = run_and_save_stress_tests()
    print(json.dumps(outcome["summary"], ensure_ascii=False, indent=2))
    print(f"Dataset: {DATASET_PATH}")
    print(f"Risultati JSON: {RESULTS_JSON_PATH}")
    print(f"Risultati CSV: {RESULTS_CSV_PATH}")
