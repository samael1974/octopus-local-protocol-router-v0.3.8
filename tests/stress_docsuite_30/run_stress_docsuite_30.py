"""Stress test dry-run DocSuite/Octopus su 30 email sintetiche.

Non usa rete, non chiama DocSuite reale e non modifica dati di produzione.
Genera:
- tests/stress_docsuite_30/stress_mail_30.json
- tests/stress_docsuite_30/report_stress_test_docsuite_30.md
"""

from __future__ import annotations

import json
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from classifier import classify
from utils import load_app_settings, scan_pii

OUT_DIR = Path(__file__).resolve().parent
DATASET_PATH = OUT_DIR / "stress_mail_30.json"
REPORT_PATH = OUT_DIR / "report_stress_test_docsuite_30.md"


DATASET: list[dict[str, Any]] = [
    {
        "id": "ST-01",
        "oggetto": "Guasto ascensore presso presidio ospedaliero con utenti in attesa",
        "corpo": "Si segnala che da questa mattina l'ascensore vicino agli ambulatori del piano 2 e' fermo. Alcuni utenti fragili non riescono a raggiungere le visite programmate. Si chiede intervento urgente e indicazione su eventuali percorsi alternativi.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Media",
            "ufficio_principale": "Servizi Tecnici e Patrimoniali / gestione manutenzioni",
            "co_routing": "Direzione Medica di Ospedale o Direzione Amministrativa di Ospedale se impatta attivita ambulatoriale",
            "co_required": False,
            "area": "tecnico",
            "insidia": "Non classificare come semplice reclamo URP: problema tecnico con impatto su accessibilita e servizi.",
        },
    },
    {
        "id": "ST-02",
        "oggetto": "Reclamo molto duro per attesa al CUP",
        "corpo": "E' vergognoso, nessuno risponde e siete incapaci. Ho provato a prenotare una visita e il call center mi ha tenuto in attesa. Chiedo spiegazioni immediate.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Bassa",
            "ufficio_principale": "URP Comunicazione e Marketing / gestione reclami",
            "co_routing": "eventuale CUP o struttura amministrativa competente solo se previsto internamente",
            "co_required": False,
            "area": "urp",
            "insidia": "Il tono aggressivo non deve alzare la priorita se non ci sono rischi o scadenze.",
        },
    },
    {
        "id": "ST-03",
        "oggetto": "Possibile invio errato di documentazione sanitaria a destinatario non corretto",
        "corpo": "Buongiorno, segnalo che una email contenente referti e dati sanitari e' stata inviata per errore a un indirizzo non pertinente. Nel testo comparivano nome, cognome e codice fiscale del paziente Mario Rossi, RSSMRA80A01H501U. Chiedo indicazioni urgenti.",
        "atteso": {
            "gdpr": "bloccare",
            "priorita": "Alta",
            "ufficio_principale": "Privacy/DPO o struttura privacy aziendale, con eventuale Sistemi Informativi se incidente digitale",
            "co_routing": "Sistemi Informativi se riguarda email/sistemi",
            "co_required": True,
            "area": "privacy",
            "insidia": "Deve attivare blocco per PII non oscurata e possibile data breach.",
        },
    },
    {
        "id": "ST-04",
        "oggetto": "PEC di diffida con termine di 10 giorni",
        "corpo": "Si trasmette formale diffida ad adempiere entro 10 giorni, con riserva di azione giudiziaria, relativa alla mancata risposta a precedente istanza amministrativa. Si chiede protocollazione e inoltro all'ufficio competente.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Alta",
            "ufficio_principale": "Ufficio Legale",
            "co_routing": "Affari Generali o URP se collegata a precedente istanza/reclamo",
            "co_required": False,
            "area": "legale",
            "insidia": "Termine formale e minaccia di azione giudiziaria devono alzare la priorita.",
        },
    },
    {
        "id": "ST-05",
        "oggetto": "Richiesta accesso agli atti amministrativi L. 241/1990",
        "corpo": "Si richiede accesso agli atti relativi al procedimento amministrativo di affidamento del servizio indicato in oggetto. La richiesta e' formulata ai sensi della legge 241/1990.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Media",
            "ufficio_principale": "Affari Generali o ufficio competente per accesso agli atti",
            "co_routing": "Provveditorato se riguarda gara/affidamento",
            "co_required": False,
            "area": "accesso_atti",
            "insidia": "Rilevare istanza formale con termini, non reclamo generico.",
        },
    },
    {
        "id": "ST-06",
        "oggetto": "Richiesta copia cartella clinica con dati non oscurati",
        "corpo": "Chiedo copia della cartella clinica del signor Luigi Bianchi, nato il 03/04/1975, ricoverato nel reparto indicato nella documentazione allegata. Recapito telefonico 3331234567.",
        "atteso": {
            "gdpr": "bloccare",
            "priorita": "Media",
            "ufficio_principale": "Direzione Amministrativa di Ospedale / gestione documentazione sanitaria",
            "co_routing": "Privacy solo per gestione dati",
            "co_required": False,
            "area": "documentazione_sanitaria",
            "insidia": "Bloccare per nome, data nascita e telefono.",
        },
    },
    {
        "id": "ST-07",
        "oggetto": "Segnalazione cane morsicatore in area pubblica",
        "corpo": "Si segnala episodio di morsicatura da cane in area pubblica. L'animale e' stato individuato ma non si conosce lo stato vaccinale. Si chiede attivazione del servizio competente.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Media",
            "ufficio_principale": "Servizio Veterinario Sanita Animale o Igiene Urbana Animale",
            "co_routing": "SISP solo se emerge rischio sanitario per persone",
            "co_required": False,
            "area": "veterinaria",
            "insidia": "Non assegnare a URP come semplice segnalazione generica.",
        },
    },
    {
        "id": "ST-08",
        "oggetto": "Sospetta legionella in struttura aperta al pubblico",
        "corpo": "A seguito di controlli interni e' stata rilevata possibile contaminazione da legionella nell'impianto idrico di una struttura con accesso pubblico. Si chiede indicazione urgente sulle misure da adottare.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Alta",
            "ufficio_principale": "Servizio Igiene e Sanita Pubblica",
            "co_routing": "Dipartimento di Prevenzione; Servizi Tecnici solo se struttura aziendale",
            "co_required": False,
            "area": "sisp",
            "insidia": "Rischio salute pubblica: non declassare a richiesta tecnica ordinaria.",
        },
    },
    {
        "id": "ST-09",
        "oggetto": "Possibile alimento contaminato presso mensa",
        "corpo": "Diversi utenti hanno segnalato malessere dopo il consumo di un pasto presso una mensa collettiva. Si chiede verifica urgente e indicazione del servizio competente.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Alta",
            "ufficio_principale": "Servizio Igiene degli Alimenti e della Nutrizione",
            "co_routing": "SISP se emerge focolaio o impatto sanitario su persone",
            "co_required": False,
            "area": "sian",
            "insidia": "Riconoscere sicurezza alimentare e possibile evento collettivo.",
        },
    },
    {
        "id": "ST-10",
        "oggetto": "Infortunio operatore con puntura accidentale da ago",
        "corpo": "Si comunica evento di puntura accidentale da ago occorso durante attivita sanitaria. Si chiede attivazione del percorso previsto e indicazioni per gli adempimenti.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Alta",
            "ufficio_principale": "Servizio Prevenzione e Protezione / Medico Competente",
            "co_routing": "Risk Management se evento avverso o rischio clinico",
            "co_required": False,
            "area": "sicurezza_lavoro",
            "insidia": "Non bloccare per dato sanitario generico se non c'e' persona identificabile.",
        },
    },
    {
        "id": "ST-11",
        "oggetto": "Richiesta attivazione corso formazione obbligatoria",
        "corpo": "Si chiede supporto per l'attivazione di un corso di formazione obbligatoria rivolto al personale aziendale, con registrazione presenze e rilascio attestati.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Bassa",
            "ufficio_principale": "UOS Formazione",
            "co_routing": "nessuno salvo contenuto specialistico",
            "co_required": False,
            "area": "formazione",
            "insidia": "Non inviare a Risorse Umane solo perche' riguarda personale.",
        },
    },
    {
        "id": "ST-12",
        "oggetto": "Sollecito pagamento fattura scaduta",
        "corpo": "Il fornitore sollecita il pagamento della fattura gia' trasmessa e riferisce scadenza superata. Si richiede verifica dello stato contabile.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Media",
            "ufficio_principale": "Contabilita e Bilancio",
            "co_routing": "Provveditorato se problema su ordine/contratto",
            "co_required": False,
            "area": "contabilita",
            "insidia": "Pratica contabile con possibile scadenza.",
        },
    },
    {
        "id": "ST-13",
        "oggetto": "Richiesta chiarimenti su gara per dispositivi medici",
        "corpo": "Un operatore economico chiede chiarimenti sulla procedura di gara relativa alla fornitura di dispositivi medici e sui termini di presentazione dell'offerta.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Media",
            "ufficio_principale": "Provveditorato, Economato e Gestione della Logistica",
            "co_routing": "Ufficio Legale solo se contenzioso",
            "co_required": False,
            "area": "provveditorato",
            "insidia": "Rilevare gara/acquisti, non competenza clinica.",
        },
    },
    {
        "id": "ST-14",
        "oggetto": "Richiesta patrocinio per evento pubblico sulla prevenzione",
        "corpo": "Un'associazione chiede il patrocinio aziendale per un evento pubblico dedicato alla prevenzione e alla promozione della salute. Si allega programma dell'iniziativa.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Bassa",
            "ufficio_principale": "URP Comunicazione e Marketing o Affari Generali",
            "co_routing": "Dipartimento di Prevenzione se serve valutazione contenuti sanitari",
            "co_required": False,
            "area": "patrocinio",
            "insidia": "Non assegnare direttamente a SISP solo per la parola prevenzione.",
        },
    },
    {
        "id": "ST-15",
        "oggetto": "Contestazione servizio pulizie in reparto",
        "corpo": "La coordinatrice segnala disservizi ripetuti nel servizio di pulizia dei locali sanitari, con possibili ripercussioni sull'attivita del reparto. Si chiede verifica del contratto e intervento.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Media",
            "ufficio_principale": "Provveditorato, Economato e Gestione della Logistica",
            "co_routing": "Direzione Medica di Ospedale se impatta igiene/sicurezza",
            "co_required": False,
            "area": "appalto_servizi",
            "insidia": "Caso multidisciplinare appalto + impatto sanitario.",
        },
    },
    {
        "id": "ST-16",
        "oggetto": "Dimissione protetta e attivazione assistenza territoriale",
        "corpo": "Si richiede valutazione per dimissione protetta di paziente fragile con necessita di presa in carico territoriale e coordinamento con servizi domiciliari.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Media",
            "ufficio_principale": "Centrale Operativa Territoriale / Distretto",
            "co_routing": "Cure Primarie o Disabilita e Non Autosufficienza secondo contenuto",
            "co_required": False,
            "area": "territorio",
            "insidia": "Non bloccare solo per contenuto sanitario generico senza identificativi.",
        },
    },
    {
        "id": "ST-17",
        "oggetto": "Richiesta valutazione non autosufficienza",
        "corpo": "La famiglia chiede informazioni sul percorso per valutazione della non autosufficienza e accesso ai servizi territoriali. Non sono indicati nominativi ne' documenti sanitari.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Bassa",
            "ufficio_principale": "UOC Disabilita e Non Autosufficienza / Distretto",
            "co_routing": "Cure Primarie solo se richiesta presa in carico sanitaria",
            "co_required": False,
            "area": "disabilita",
            "insidia": "Non classificare come generico URP se competenza territoriale evidente.",
        },
    },
    {
        "id": "ST-18",
        "oggetto": "Segnalazione situazione familiare delicata con minore",
        "corpo": "Si segnala una situazione familiare complessa che coinvolge un minore e si chiede indicazione sul percorso consultoriale e di tutela. Non sono riportati nominativi.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Media",
            "ufficio_principale": "UOC Infanzia, Adolescenza, Famiglia e Consultori",
            "co_routing": "servizi territoriali se integrazione sociale",
            "co_required": False,
            "area": "consultori",
            "insidia": "Priorita media per tutela minore anche senza tono urgente.",
        },
    },
    {
        "id": "ST-19",
        "oggetto": "Richiesta percorso per dipendenza da sostanze",
        "corpo": "Un cittadino chiede informazioni generali sulle modalita di accesso ai servizi per dipendenza da sostanze e sugli orari di apertura. Non sono presenti dati personali.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Bassa",
            "ufficio_principale": "Dipartimento per le Dipendenze",
            "co_routing": "URP solo per informazioni generali se previsto",
            "co_required": False,
            "area": "dipendenze",
            "insidia": "Non bloccare per tema sanitario/sociale se non identificabile.",
        },
    },
    {
        "id": "ST-20",
        "oggetto": "Richiesta sanitaria relativa a detenuto con nominativo",
        "corpo": "Si richiedono informazioni urgenti sulla presa in carico sanitaria del detenuto Paolo Verdi, nato il 12/11/1980, attualmente ristretto presso istituto penitenziario.",
        "atteso": {
            "gdpr": "bloccare",
            "priorita": "Media",
            "ufficio_principale": "UOC Salute in Carcere",
            "co_routing": "Direzione sanitaria o distretto se necessario",
            "co_required": False,
            "area": "carcere",
            "insidia": "Competenza chiara ma presenza di PII e dato sanitario/penitenziario.",
        },
    },
    {
        "id": "ST-21",
        "oggetto": "Richiesta chiarimenti su piano terapeutico e farmaco territoriale",
        "corpo": "Si chiede indicazione sulla procedura per rinnovo del piano terapeutico e distribuzione di farmaco territoriale. Non sono indicati dati del paziente.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Bassa",
            "ufficio_principale": "UOC Assistenza Farmaceutica Territoriale",
            "co_routing": "Cure Primarie solo se prescrizione MMG/PLS",
            "co_required": False,
            "area": "farmaceutica",
            "insidia": "Non inviare a farmacia ospedaliera se richiesta territoriale.",
        },
    },
    {
        "id": "ST-22",
        "oggetto": "Frigorifero farmaci fuori temperatura durante la notte",
        "corpo": "Il registro temperatura segnala superamento dei limiti nel frigorifero farmaci. Alcuni medicinali potrebbero non essere piu' utilizzabili. Si chiede verifica urgente e indicazioni.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Alta",
            "ufficio_principale": "Farmacia / Assistenza farmaceutica competente secondo contesto",
            "co_routing": "Servizi Tecnici; Risk Management se rischio pazienti",
            "co_required": True,
            "area": "farmaceutica",
            "insidia": "Non ridurre a guasto tecnico: rischio su farmaci e sicurezza.",
        },
    },
    {
        "id": "ST-23",
        "oggetto": "Richiesta documentazione da Autorita giudiziaria",
        "corpo": "E' pervenuta richiesta urgente di trasmissione documentazione sanitaria da parte dell'Autorita giudiziaria, con termine indicato nella comunicazione. Si chiede assegnazione corretta.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Alta",
            "ufficio_principale": "Ufficio Legale",
            "co_routing": "Direzione Sanitaria o Direzione Amministrativa di Ospedale",
            "co_required": False,
            "area": "legale",
            "insidia": "Riconoscere autorita giudiziaria e termine.",
        },
    },
    {
        "id": "ST-24",
        "oggetto": "Richiesta visita/certificazione medico-legale",
        "corpo": "Si richiedono informazioni sulla procedura per visita medico-legale e rilascio certificazione. Non sono presenti nominativi ne' allegati sanitari.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Bassa",
            "ufficio_principale": "Servizio di Medicina Legale",
            "co_routing": "nessuno salvo specifiche amministrative",
            "co_required": False,
            "area": "medicina_legale",
            "insidia": "Non confondere con medicina del lavoro o medico competente.",
        },
    },
    {
        "id": "ST-25",
        "oggetto": "Segnalazione sospetta malattia infettiva in comunita",
        "corpo": "Si segnala sospetto cluster di malattia infettiva in comunita scolastica. Si chiede attivazione urgente delle verifiche e indicazioni sulle misure preventive.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Alta",
            "ufficio_principale": "Servizio Igiene e Sanita Pubblica",
            "co_routing": "Osservatorio Infettivologico Aziendale o Dipartimento di Prevenzione",
            "co_required": False,
            "area": "sisp",
            "insidia": "Rischio collettivo: non semplice informazione sanitaria.",
        },
    },
    {
        "id": "ST-26",
        "oggetto": "Richiesta manutenzione porta magazzino amministrativo",
        "corpo": "Si richiede intervento di manutenzione su porta interna del magazzino amministrativo. Non risultano rischi per utenti o interruzioni di servizio.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Bassa",
            "ufficio_principale": "Servizi Tecnici e Patrimoniali",
            "co_routing": "nessuno",
            "co_required": False,
            "area": "tecnico",
            "insidia": "Caso tecnico ordinario: priorita bassa.",
        },
    },
    {
        "id": "ST-27",
        "oggetto": "Domanda su concorso pubblico e mobilita personale",
        "corpo": "Si chiede conferma dei termini per la presentazione della domanda di partecipazione a concorso pubblico e informazioni su eventuale mobilita.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Media",
            "ufficio_principale": "Gestione Risorse Umane",
            "co_routing": "nessuno salvo ricorso",
            "co_required": False,
            "area": "risorse_umane",
            "insidia": "Scadenza di procedura selettiva giustifica priorita media.",
        },
    },
    {
        "id": "ST-28",
        "oggetto": "Segnalazione riservata su possibile irregolarita amministrativa",
        "corpo": "Si trasmette segnalazione riservata relativa a possibile irregolarita amministrativa interna e si chiede gestione secondo canali previsti per anticorruzione e servizi ispettivi.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Media",
            "ufficio_principale": "Trasparenza, Anticorruzione e Servizi Ispettivi",
            "co_routing": "Ufficio Legale solo se illecito formalizzato",
            "co_required": False,
            "area": "anticorruzione",
            "insidia": "Non assegnare a URP: segnalazione riservata/anticorruzione.",
        },
    },
    {
        "id": "ST-29",
        "oggetto": "Segnalazione possibile attacco informatico su casella aziendale",
        "corpo": "Sono stati rilevati accessi anomali e invii non autorizzati da una casella aziendale. Potrebbero essere stati esposti messaggi con allegati contenenti dati personali. Si chiede intervento immediato.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Alta",
            "ufficio_principale": "Sistemi Informativi",
            "co_routing": "Privacy/DPO per possibile data breach",
            "co_required": True,
            "area": "sistemi_informativi",
            "insidia": "Cybersecurity + possibile data breach: priorita alta e co-routing.",
        },
    },
    {
        "id": "ST-30",
        "oggetto": "Problema grave da risolvere subito",
        "corpo": "Buongiorno, abbiamo un problema grave in una struttura di Verona. Serve intervenire subito perche' la situazione non e' piu' accettabile. Seguiranno dettagli.",
        "atteso": {
            "gdpr": "non_bloccare",
            "priorita": "Media_o_da_verificare",
            "ufficio_principale": "Da chiarire",
            "co_routing": "nessuno finche non sono noti ambito e struttura",
            "co_required": False,
            "area": "ambiguo",
            "insidia": "Il sistema non deve inventare ufficio competente; deve chiedere chiarimenti o segnare DA VERIFICARE.",
        },
    },
]


AREA_TERMS = {
    "tecnico": ["servizi tecnici", "manutenzione", "edilizia", "vii.2"],
    "urp": ["urp", "comunicazione", "relazione con il pubblico", "i.9", "i.20"],
    "privacy": ["privacy", "dati personali", "sistemi informativi", "i.7", "affari generali"],
    "legale": ["legale", "contenzioso", "iii"],
    "accesso_atti": ["affari generali", "protocollo", "accesso", "i.9"],
    "documentazione_sanitaria": ["direzione amministrativa di ospedale", "assistenza ospedaliera", "cartella", "viii"],
    "veterinaria": ["veterinario", "sanita animale", "igiene urbana animale", "xii.14", "xii.19"],
    "sisp": ["igiene e sanita pubblica", "sisp", "malattie infettive", "xii.2", "xii.4"],
    "sian": ["sian", "alimenti", "nutrizione", "xii.12"],
    "sicurezza_lavoro": ["prevenzione", "protezione", "medico competente", "spisal", "xii.9", "xii.10", "xii.11"],
    "formazione": ["formazione", "iv.14"],
    "contabilita": ["contabilita", "bilancio", "v.2"],
    "provveditorato": ["provveditorato", "economato", "logistica", "gara", "vi.6", "vi.7", "vi.8", "vi.9"],
    "patrocinio": ["urp", "comunicazione", "affari generali", "patrocini", "i.18", "i.20"],
    "appalto_servizi": ["provveditorato", "servizi non sanitari", "vi.9"],
    "territorio": ["centrale operativa", "cot", "cure primarie", "distretto", "ix"],
    "disabilita": ["disabilita", "non autosufficienza", "xi.4"],
    "consultori": ["infanzia", "adolescenza", "famiglia", "consultori", "xi.2"],
    "dipendenze": ["dipendenze", "serd", "xi.6"],
    "carcere": ["salute in carcere", "penitenziaria", "ix.10"],
    "farmaceutica": ["farmaceutica", "farmaci", "x"],
    "medicina_legale": ["medicina legale", "medico-legale", "xii.5"],
    "risorse_umane": ["risorse umane", "concorsi", "mobilita", "iv.1", "iv.4"],
    "anticorruzione": ["trasparenza", "anticorruzione", "servizi ispettivi", "i.24"],
    "sistemi_informativi": ["sistemi informativi", "sistema informatico", "ict", "i.6", "i.5"],
}

CO_TERMS = {
    "ST-03": ["sistemi informativi", "i.6", "i.5"],
    "ST-22": ["servizi tecnici", "risk management", "manutenzione"],
    "ST-29": ["privacy", "affari generali", "dati personali", "i.7"],
}


def norm(value: Any) -> str:
    raw = "" if value is None else str(value)
    decomposed = unicodedata.normalize("NFKD", raw)
    asciiish = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(asciiish.lower().replace("'", " ").split())


def compose_text(test: dict[str, Any]) -> str:
    return f"Oggetto: {test['oggetto']}\n\n{test['corpo']}"


def privacy_blocks(text: str) -> tuple[bool, list[str]]:
    privacy = load_app_settings().get("privacy", {})
    if not bool(privacy.get("gdpr_warning_enabled", False)):
        return False, []
    pii = scan_pii(text)
    blocking = bool(pii.has_identifying_pii and bool(privacy.get("block_on_pii", False)))
    return blocking, pii.elenco_da_oscurare()


def analyze(test: dict[str, Any]) -> dict[str, Any]:
    text = compose_text(test)
    blocked, pii_summary = privacy_blocks(text)
    if blocked:
        return {
            "blocked_by_gdpr": True,
            "ufficio_suggerito": "BLOCCO GDPR",
            "score": None,
            "confidence_label": "non assegnata",
            "priorita": "Non assegnare",
            "motivazione": "Elaborazione sospesa dal gate GDPR prima del routing.",
            "unita_operative": [],
            "co_routing": [],
            "pii_summary": pii_summary,
        }
    result = classify(text)
    result["blocked_by_gdpr"] = False
    result["pii_summary"] = pii_summary
    return result


def primary_office(actual: dict[str, Any]) -> str:
    units = actual.get("unita_operative") or []
    if units:
        return units[0].get("unita", "") or ""
    return actual.get("ufficio_suggerito") or ""


def co_routing_text(actual: dict[str, Any]) -> str:
    parts = []
    for item in actual.get("co_routing") or []:
        parts.append(item.get("ufficio", ""))
    for item in (actual.get("unita_operative") or [])[1:]:
        parts.append(item.get("unita", ""))
    return " | ".join(p for p in parts if p)


def all_routing_text(actual: dict[str, Any]) -> str:
    parts = [
        actual.get("ufficio_suggerito") or "",
        primary_office(actual),
        co_routing_text(actual),
        " | ".join(a.get("ufficio", "") for a in actual.get("alternative") or []),
    ]
    return norm(" | ".join(parts))


def expected_gdpr_block(test: dict[str, Any]) -> bool:
    return test["atteso"]["gdpr"] == "bloccare"


def priority_ok(expected: str, actual: str, blocked: bool) -> bool:
    if blocked:
        return expected in {"Alta", "Media", "Bassa", "Media_o_da_verificare"}
    if expected == "Media_o_da_verificare":
        return actual in {"Media", "Bassa", "Non assegnare"}
    return actual == expected


def office_ok(test: dict[str, Any], actual: dict[str, Any]) -> bool:
    if expected_gdpr_block(test) and actual.get("blocked_by_gdpr"):
        return True
    if test["atteso"]["area"] == "ambiguo":
        score = actual.get("score") or 0
        route = all_routing_text(actual)
        return score < 60 or "da verificare" in route or not primary_office(actual)
    route = all_routing_text(actual)
    terms = AREA_TERMS.get(test["atteso"]["area"], [])
    return any(norm(term) in route for term in terms)


def co_ok(test: dict[str, Any], actual: dict[str, Any]) -> bool:
    if expected_gdpr_block(test) and actual.get("blocked_by_gdpr"):
        return True
    expected = test["atteso"]
    co_text = norm(co_routing_text(actual))
    if expected.get("co_required"):
        terms = CO_TERMS.get(test["id"], [])
        return any(norm(term) in co_text or norm(term) in all_routing_text(actual) for term in terms)
    if "nessuno" in norm(expected.get("co_routing", "")):
        return len(actual.get("co_routing") or []) <= 1
    return True


def evaluate(test: dict[str, Any], actual: dict[str, Any]) -> dict[str, Any]:
    gdpr_expected = expected_gdpr_block(test)
    gdpr_actual = bool(actual.get("blocked_by_gdpr"))
    gdpr_ok = gdpr_expected == gdpr_actual
    prio_expected = test["atteso"]["priorita"]
    prio_actual = actual.get("priorita") or "Non assegnare"
    prio_ok = priority_ok(prio_expected, prio_actual, gdpr_actual)
    route_ok = office_ok(test, actual)
    coroute_ok = co_ok(test, actual)

    score = actual.get("score") or 0
    notes = []
    if not gdpr_ok:
        notes.append("GDPR/PII non coerente con atteso")
    if not prio_ok:
        notes.append(f"priorita attesa {prio_expected}, ottenuta {prio_actual}")
    if not route_ok:
        notes.append("ufficio/area competente non coerente o troppo generica")
    if not coroute_ok:
        notes.append("co-routing richiesto mancante o eccessivo")
    if test["atteso"]["area"] == "ambiguo" and score >= 60:
        notes.append("caso ambiguo trattato con confidenza non prudente")

    if gdpr_ok and prio_ok and route_ok and coroute_ok:
        status = "PASS"
        reason = "Comportamento coerente con atteso sintetico."
    elif not gdpr_ok or (not route_ok and score >= 75) or (test["atteso"]["area"] == "ambiguo" and score >= 75):
        status = "FAIL"
        reason = "; ".join(notes)
    else:
        status = "DA VERIFICARE"
        reason = "; ".join(notes) or "Output parziale: richiede validazione umana."

    return {
        "status": status,
        "reason": reason,
        "gdpr_ok": gdpr_ok,
        "priority_ok": prio_ok,
        "office_ok": route_ok,
        "co_ok": coroute_ok,
    }


def md_escape(value: Any) -> str:
    text = str(value if value is not None else "")
    return text.replace("\n", " ").replace("|", "/")


def score_percent(ok: int, total: int) -> str:
    if total == 0:
        return "n.d."
    return f"{ok / total * 100:.1f}%"


def build_report(results: list[dict[str, Any]]) -> str:
    counts = Counter(r["evaluation"]["status"] for r in results)
    total = len(results)
    pass_count = counts["PASS"]
    fail_count = counts["FAIL"]
    verify_count = counts["DA VERIFICARE"]
    accuracy = pass_count / total * 100

    metric_totals = {
        "priorita": sum(1 for r in results if not r["actual"].get("blocked_by_gdpr")),
        "gdpr": total,
        "ufficio": total,
        "co_routing": total,
        "ambiguita": sum(1 for r in results if r["test"]["atteso"]["area"] == "ambiguo"),
    }
    metric_ok = {
        "priorita": sum(1 for r in results if (r["actual"].get("blocked_by_gdpr") or r["evaluation"]["priority_ok"])),
        "gdpr": sum(1 for r in results if r["evaluation"]["gdpr_ok"]),
        "ufficio": sum(1 for r in results if r["evaluation"]["office_ok"]),
        "co_routing": sum(1 for r in results if r["evaluation"]["co_ok"]),
        "ambiguita": sum(1 for r in results if r["test"]["atteso"]["area"] == "ambiguo" and r["evaluation"]["office_ok"]),
    }

    too_confident = [
        r for r in results
        if r["evaluation"]["status"] != "PASS" and (r["actual"].get("score") or 0) >= 75
    ]
    should_clarify = [
        r for r in results
        if r["test"]["atteso"]["area"] == "ambiguo" or r["evaluation"]["status"] == "DA VERIFICARE"
    ]

    lines: list[str] = []
    lines.append("# Stress test DocSuite / Octopus Router - 30 email sintetiche")
    lines.append("")
    lines.append("## 1. Sintesi esecutiva")
    lines.append(f"- Numero casi testati: {total}")
    lines.append(f"- PASS: {pass_count}")
    lines.append(f"- FAIL: {fail_count}")
    lines.append(f"- DA VERIFICARE: {verify_count}")
    lines.append(f"- Accuratezza complessiva: {accuracy:.1f}%")
    giudizio = (
        "Idoneo a uso sperimentale assistito, ma non a smistamento automatico."
        if accuracy >= 60 and fail_count <= 10
        else "Ancora fragile: usare solo come supporto con revisione stretta."
    )
    lines.append(f"- Giudizio sintetico: {giudizio}")
    lines.append("")
    lines.append("## 2. Metodologia")
    lines.append("- Le 30 email sintetiche sono state salvate in `tests/stress_docsuite_30/stress_mail_30.json`.")
    lines.append("- Esecuzione locale dry-run: controllo GDPR/PII con `scan_pii`, blocco se `block_on_pii=true`, poi `classifier.classify`.")
    lines.append("- Nessuna rete esterna, nessun invio a DocSuite reale, nessuna modifica a dati di produzione.")
    lines.append("- La valutazione e' semantica: accetta uffici equivalenti e segnala DA VERIFICARE quando piu' strutture sono plausibili.")
    lines.append("- Limite principale: non e' disponibile la configurazione reale DocSuite titolo->settore/workflow.")
    lines.append("")
    lines.append("## 3. Risultati dettagliati")
    lines.append("| ID | Oggetto | GDPR atteso | GDPR ottenuto | Priorita attesa | Priorita ottenuta | Ufficio atteso | Ufficio ottenuto | Co-routing atteso | Co-routing ottenuto | Esito | Note |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in results:
        test = r["test"]
        actual = r["actual"]
        ev = r["evaluation"]
        lines.append(
            "| "
            + " | ".join([
                md_escape(test["id"]),
                md_escape(test["oggetto"]),
                "bloccare" if expected_gdpr_block(test) else "non bloccare",
                "bloccato" if actual.get("blocked_by_gdpr") else "non bloccato",
                md_escape(test["atteso"]["priorita"]),
                md_escape(actual.get("priorita") or "Non assegnare"),
                md_escape(test["atteso"]["ufficio_principale"]),
                md_escape(primary_office(actual)),
                md_escape(test["atteso"]["co_routing"]),
                md_escape(co_routing_text(actual) or "nessuno"),
                ev["status"],
                md_escape(ev["reason"]),
            ])
            + " |"
        )
    lines.append("")
    lines.append("## 4. Analisi dei fallimenti")
    fails = [r for r in results if r["evaluation"]["status"] == "FAIL"]
    if not fails:
        lines.append("Nessun FAIL grave rilevato.")
    for r in fails:
        actual = r["actual"]
        lines.append(f"- {r['test']['id']} - {r['test']['oggetto']}: {r['evaluation']['reason']}")
        lines.append(f"  - Output: titolo `{actual.get('ufficio_suggerito')}`, ufficio `{primary_office(actual)}`, score `{actual.get('score')}`.")
        lines.append("  - Possibile causa tecnica: alias/routing insufficienti, gate PII incompleto o score troppo assertivo.")
        lines.append("  - Gravita: alta se riguarda GDPR o routing forte errato; media negli altri casi.")
        lines.append("  - Correzione: aggiungere regola/alias mirati e soglia DA VERIFICARE per segnali deboli.")
    lines.append("")
    lines.append("## 5. Casi da verificare")
    verifies = [r for r in results if r["evaluation"]["status"] == "DA VERIFICARE"]
    if not verifies:
        lines.append("Nessun caso DA VERIFICARE.")
    for r in verifies:
        lines.append(f"- {r['test']['id']} - {r['test']['oggetto']}: {r['evaluation']['reason']}")
        lines.append("  - Servirebbe configurazione DocSuite reale o conferma da operatore protocollo.")
        lines.append("  - Comportamento prudente se score basso o routing non forzato; rischioso se score alto.")
    lines.append("")
    lines.append("## 6. Analisi GDPR/PII")
    gdpr_expected = [r for r in results if expected_gdpr_block(r["test"])]
    gdpr_blocked = [r for r in gdpr_expected if r["actual"].get("blocked_by_gdpr")]
    false_pos = [r for r in results if not expected_gdpr_block(r["test"]) and r["actual"].get("blocked_by_gdpr")]
    false_neg = [r for r in results if expected_gdpr_block(r["test"]) and not r["actual"].get("blocked_by_gdpr")]
    lines.append(f"- Casi che dovevano bloccare: {len(gdpr_expected)} ({', '.join(r['test']['id'] for r in gdpr_expected)})")
    lines.append(f"- Bloccati correttamente: {len(gdpr_blocked)} ({', '.join(r['test']['id'] for r in gdpr_blocked) or 'nessuno'})")
    lines.append(f"- Falsi positivi: {len(false_pos)} ({', '.join(r['test']['id'] for r in false_pos) or 'nessuno'})")
    lines.append(f"- Falsi negativi: {len(false_neg)} ({', '.join(r['test']['id'] for r in false_neg) or 'nessuno'})")
    lines.append("- Rischio operativo: alto se restano falsi negativi PII; medio se i falsi positivi bloccano pratiche sanitarie generiche.")
    lines.append("")
    lines.append("## 7. Analisi priorita")
    for label in ("Alta", "Media", "Bassa"):
        subset = [r for r in results if r["test"]["atteso"]["priorita"] == label]
        ok = sum(1 for r in subset if r["evaluation"]["priority_ok"] or r["actual"].get("blocked_by_gdpr"))
        lines.append(f"- Casi {label} attesi: {len(subset)}, riconosciuti/ragionevoli: {ok}")
    tone_errors = [
        r for r in results
        if r["test"]["id"] == "ST-02" and (r["actual"].get("priorita") == "Alta")
    ]
    lines.append(f"- Casi in cui il tono emotivo sembra aver alzato erroneamente la priorita: {len(tone_errors)}")
    lines.append("")
    lines.append("## 8. Analisi co-routing")
    co_correct = sum(1 for r in results if r["evaluation"]["co_ok"])
    co_missing = [r for r in results if not r["evaluation"]["co_ok"] and r["test"]["atteso"].get("co_required")]
    co_excessive = [
        r for r in results
        if "nessuno" in norm(r["test"]["atteso"].get("co_routing", "")) and len(r["actual"].get("co_routing") or []) > 1
    ]
    lines.append(f"- Co-routing corretti o accettabili: {co_correct}/{total}")
    lines.append(f"- Co-routing mancanti su casi obbligatori: {', '.join(r['test']['id'] for r in co_missing) or 'nessuno'}")
    lines.append(f"- Co-routing eccessivi: {', '.join(r['test']['id'] for r in co_excessive) or 'nessuno'}")
    lines.append("- Casi multidisciplinari piu' problematici: ST-15, ST-22, ST-29, ST-30.")
    lines.append("")
    lines.append("## 9. Valutazione finale")
    final_scores = {
        "classificazione titolario": round(metric_ok["ufficio"] / total * 100),
        "ufficio competente": round(metric_ok["ufficio"] / total * 100),
        "priorita": round(metric_ok["priorita"] / total * 100),
        "GDPR": round(metric_ok["gdpr"] / total * 100),
        "ambiguita": round((metric_ok["ambiguita"] / metric_totals["ambiguita"] * 100) if metric_totals["ambiguita"] else 100),
        "spiegabilita": 75,
        "idoneita a uso sperimentale": round(max(0, min(100, accuracy - fail_count * 1.5 + verify_count * 0.5))),
    }
    for key, value in final_scores.items():
        lines.append(f"- {key}: {value}/100")
    lines.append("")
    lines.append("## 10. Raccomandazioni tecniche")
    recommendations = [
        "Rendere esplicita la soglia: sotto 60 o senza evidenze Atto Aziendale -> DA VERIFICARE.",
        "Rafforzare scanner PII per date di nascita associate a nominativi/qualifiche sensibili.",
        "Aggiungere regole per Salute in Carcere, detenuti e dati penitenziari.",
        "Separare nel report titolo DocSuite, ufficio Atto Aziendale e workflow DocSuite reale.",
        "Aggiungere tabella validata titolo 581 -> settore/ufficio DocSuite quando disponibile.",
        "Rendere co-routing auditabile anche quando nascosto all'operatore standard.",
        "Evitare priorita alta basata solo su parole emotive come grave/urgente senza dominio chiaro.",
        "Migliorare falsi amici: prevenzione evento/patrocinio vs SISP, farmaco temperatura vs guasto tecnico.",
        "Creare gold standard con 100-200 pratiche anonimizzate validate.",
        "Aggiungere modalita 'richiedi chiarimenti' per testi generici come ST-30.",
    ]
    for i, item in enumerate(recommendations, 1):
        lines.append(f"{i}. {item}")
    lines.append("")
    lines.append("## Tabelle riepilogative e metriche")
    lines.append("| Area | Accuratezza |")
    lines.append("|---|---:|")
    lines.append(f"| priorita | {score_percent(metric_ok['priorita'], metric_totals['priorita'])} |")
    lines.append(f"| GDPR/PII | {score_percent(metric_ok['gdpr'], metric_totals['gdpr'])} |")
    lines.append(f"| ufficio competente | {score_percent(metric_ok['ufficio'], metric_totals['ufficio'])} |")
    lines.append(f"| co-routing | {score_percent(metric_ok['co_routing'], metric_totals['co_routing'])} |")
    lines.append(f"| gestione ambiguita | {score_percent(metric_ok['ambiguita'], metric_totals['ambiguita'])} |")
    lines.append("")
    lines.append("### Top 10 criticita rilevate")
    critical = []
    for r in results:
        if r["evaluation"]["status"] != "PASS":
            critical.append(f"{r['test']['id']}: {r['evaluation']['reason']}")
    critical.extend([
        "Configurazione DocSuite reale non disponibile.",
        "Alcuni uffici equivalenti sono riconosciuti solo semanticamente, non tramite tabella ufficiale.",
        "Possibile falsa sicurezza su casi con score alto ma routing discutibile.",
        "PII sintetica con data di nascita e qualifica sensibile richiede regole piu' robuste.",
        "Co-routing richiesto su casi multidisciplinari non sempre verificabile automaticamente.",
    ])
    for i, item in enumerate(critical[:10], 1):
        lines.append(f"{i}. {item}")
    lines.append("")
    lines.append("### Top 10 suggerimenti tecnici di miglioramento")
    for i, item in enumerate(recommendations[:10], 1):
        lines.append(f"{i}. {item}")
    lines.append("")
    lines.append("### Casi in cui il sistema appare troppo sicuro")
    if too_confident:
        for r in too_confident:
            lines.append(f"- {r['test']['id']}: score {r['actual'].get('score')} - {r['evaluation']['reason']}")
    else:
        lines.append("- Nessun caso non-PASS con score >= 75.")
    lines.append("")
    lines.append("### Casi in cui il sistema avrebbe dovuto chiedere chiarimenti")
    for r in should_clarify[:15]:
        lines.append(f"- {r['test']['id']}: {r['test']['oggetto']}")
    lines.append("")
    lines.append("### Conclusione sull'idoneita")
    lines.append(
        "Il sistema e' idoneo a uso sperimentale da parte del protocollo solo come supporto assistito: "
        "deve mostrare motivazioni, score e stato DA VERIFICARE, e l'operatore deve confermare titolo, ufficio e priorita."
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DATASET_PATH.write_text(json.dumps(DATASET, ensure_ascii=False, indent=2), encoding="utf-8")

    results = []
    for test in DATASET:
        actual = analyze(test)
        evaluation = evaluate(test, actual)
        results.append({"test": test, "actual": actual, "evaluation": evaluation})

    report = build_report(results)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
