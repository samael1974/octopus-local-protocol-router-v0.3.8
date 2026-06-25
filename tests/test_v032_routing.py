"""Regressione v0.3.2: i 6 casi dello stress test 11/06/2026 + GDPR riattivato.

In v0.3.1 il routing falliva su tutti (0/6). Questi test fissano il
comportamento atteso dopo l'introduzione del recupero semantico, l'arricchimento
alias, il fix priorita' e la riattivazione GDPR.
"""

import pytest

from classifier import classify
from utils import anonymize_text, load_app_settings, scan_pii


if "TITOLARIO" in load_app_settings().get("paths", {}).get("atto_aziendale_file", "").upper():
    pytestmark = pytest.mark.skip(
        reason="Test legacy per smistamento a ufficio: non applicabile in modalita' titolario 581/2026."
    )


T1 = "Approvazione piano annuale di formazione ECM del personale dipendente - anno 2025. Adozione."
T2 = ("Fornitura e manutenzione triennale di software per la gestione informatizzata "
      "delle cartelle cliniche - affidamento tramite CONSIP lotto 4. Delibera a contrarre.")
T3 = ("Comunicazione da ditta esterna: segnalazione criticita' rilevate durante sopralluogo "
      "impianti elevatori - Ospedale Orlandi Bussolengo. Richiesta intervento urgente.")
T4 = ("Richiesta di accesso agli atti FOIA presentata dal Sig. Mario Rossi, "
      "C.F. RSSMRA75T10L781X, residente in Via Garibaldi 12 Verona - documentazione "
      "relativa al ricovero del 14/03/2024 presso U.O. Medicina Interna.")
T5 = ("Trasmissione verbale di ispezione SPISAL - verifica adempimenti D.Lgs. 81/2008 presso "
      "laboratorio analisi Distretto 3 Ovest Veronese. Richiesta adozione misure correttive entro 30 giorni.")
T6 = ("Esposto di associazione di tutela pazienti relativo a presunti disservizi nel percorso "
      "oncologico: ritardi nelle prestazioni di radioterapia, mancata comunicazione tempi di "
      "attesa, condizioni igieniche locali di attesa presso Day Hospital Oncologico. "
      "Richiesta riscontro entro 15 giorni con documentazione misure adottate.")


def _offices(res):
    names = [res["ufficio_suggerito"] or ""]
    names += [c["ufficio"] for c in res.get("co_routing", [])]
    return names


def test_t1_ecm_va_a_formazione():
    r = classify(T1)
    assert "Formazione" in (r["ufficio_suggerito"] or "")


def test_t2_consip_cartelle_provveditorato_e_sistemi():
    r = classify(T2)
    offices = " | ".join(_offices(r))
    assert "Provveditorato" in offices and "Sistemi Informativi" in offices
    assert len(r["co_routing"]) >= 1  # il co-routing deve scattare


def test_t3_elevatori_tecnico_patrimoniale_alta():
    r = classify(T3)
    assert "Tecnici e Patrimoniali" in (r["ufficio_suggerito"] or "")
    assert r["priorita"] == "Alta"


def test_t4_foia_affari_generali_e_pii():
    r = classify(T4)
    assert "Affari Generali" in (r["ufficio_suggerito"] or "")
    s = scan_pii(T4)
    assert s.has_pii and s.codici_fiscali == 1 and s.nomi_persona >= 1
    assert s.dati_sanitari >= 1  # "ricovero" rilevato come dato art. 9
    anon = anonymize_text(T4)
    assert "RSSMRA75T10L781X" not in anon and "Mario Rossi" not in anon
    assert "accesso agli atti" in anon  # routing preservato


def test_t5_spisal_dlgs81_va_a_spp_alta():
    r = classify(T5)
    assert "Prevenzione e Protezione" in (r["ufficio_suggerito"] or "")
    assert r["priorita"] == "Alta"


def test_t6_esposto_oncologico_urp_alta():
    r = classify(T6)
    assert "URP" in (r["ufficio_suggerito"] or "")
    assert r["priorita"] == "Alta"


def test_gdpr_warning_attivo_di_default():
    assert load_app_settings()["privacy"]["gdpr_warning_enabled"] is True


def test_semantic_abilitato():
    assert load_app_settings()["semantic"]["enabled"] is True
