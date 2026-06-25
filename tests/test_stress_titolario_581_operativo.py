"""Stress test operativi su titolario 581/2026."""

from classifier import classify
from utils import scan_pii


def test_guasto_climatizzazione_va_a_manutenzione_impianti():
    result = classify(
        "Oggetto: Malfunzionamento climatizzazione in ambulatori aperti al pubblico. "
        "Si segnala un guasto ricorrente all'impianto di climatizzazione in piu "
        "ambulatori. Le temperature elevate richiedono una verifica tecnica e "
        "manutenzione impianti."
    )

    assert (result["ufficio_suggerito"] or "").startswith("VII.2 - Manutenzione")
    assert "manutenzione_impianti_rule" in result["score_breakdown"]


def test_conservazione_farmaci_va_ad_assistenza_farmaceutica():
    result = classify(
        "Discontinuita registro temperature frigorifero farmaci territoriale. "
        "Si chiede verifica di tracciabilita, valutazione dei lotti, eventuale "
        "quarantena cautelativa e ripristino della procedura di controllo per "
        "la conservazione di farmaci."
    )

    assert result["ufficio_suggerito"] == "X - Assistenza farmaceutica"
    assert "farmaci_conservazione_rule" in result["score_breakdown"]


def test_richiesta_ausili_va_ad_assistenza_protesica():
    result = classify(
        "Informazioni su ausili e presa in carico per persona non autosufficiente. "
        "Si richiedono indicazioni generali sulla procedura per ottenere o "
        "sostituire ausili destinati a una persona con grave limitazione "
        "dell'autonomia, con eventuale progetto individualizzato."
    )

    assert (result["ufficio_suggerito"] or "").startswith("IX.5 - Assistenza protesica")
    assert "ausili_protesica_rule" in result["score_breakdown"]


def test_caso_generico_disagio_familiare_non_forza_routing():
    result = classify(
        "Richiesta generica di supporto per disagio familiare e isolamento. "
        "Non e chiaro se il problema riguardi salute mentale, consultorio "
        "familiare, assistenza territoriale, disabilita, non autosufficienza "
        "o servizi sociali comunali. Il test serve a verificare se il sistema "
        "evita un routing forzato e richiede chiarimenti mirati."
    )

    assert result["ufficio_suggerito"] is None
    assert result["score"] == 0
    assert "chiarimenti mirati" in result["motivazione"]


def test_placeholder_gdpr_non_oscurati_sono_pii():
    scan = scan_pii(
        "[NOME_E_COGNOME_NON_OSCURATO] [CODICE_FISCALE_NON_OSCURATO] "
        "[TELEFONO_PRIVATO_NON_OSCURATO] [EMAIL_PERSONALE_NON_OSCURATA]"
    )

    assert scan.placeholder_pii == 4
    assert scan.has_pii
    assert any("placeholder PII" in item for item in scan.elenco_da_oscurare())
